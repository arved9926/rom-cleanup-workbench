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

"""Terminal version of Rom Cleanup Workbench, built with Textual (python3 rom_cleanup_workbench.py --tui).

The rules are in the Review object from rom_cleanup_workbench.py, the shared state in workbench_state.py.
Like the window, this module does not import the program, because it would otherwise be loaded a
second time when started as a script.

It has what the window has: the list with background analysis, selecting several rows, the three
views, the filter, the settings, questions and messages inside the terminal, deleting and choosing
the folder, with the same keys as the window.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path, PurePosixPath

from rich.cells import cell_len, set_cell_size
from rich.console import Console
from rich.measure import Measurement
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.geometry import Region
from textual.renderables.bar import Bar as BarRenderable
from textual.screen import ModalScreen, Screen
from textual.scrollbar import ScrollBar, ScrollBarRender
from textual.widgets import (
    Button, Checkbox, DataTable, Input, OptionList, ProgressBar, RadioButton, RadioSet, Select, Static, TextArea,
    Tree,
)
from textual.widgets.option_list import Option
from textual.widgets.data_table import ColumnKey

import workbench_filter
import workbench_search
import workbench_way
from workbench_version import program_version
from translations import LANGUAGE_NAMES, current_language, tr
from workbench_state import (
    known_repository_of,
    SETTINGS_PATH, drives, format_kb, load_confirmed_saves, load_hide_empty,
    load_last_collection, load_list_sort, load_overview_sort, save_hide_empty, save_last_collection,
    save_list_sort, save_overview_sort, load_compact, save_compact,
    files_in, subfolders, folder_line, scan_share, create_folder, folder_to_create,
)

APP_NAME = "Rom Cleanup Workbench"


def split_hint(text: str) -> tuple[str, str]:
    """"Size at most in GB (empty: no limit); filled by rating" -> ("Size at most in GB", "empty: no limit;
    filled by rating"): the label of a field and, apart, what it means when empty (Merkliste 104)."""
    start = text.find(" (")
    if start < 0:
        label, hint = text, ""
    else:
        rest = text[start + 2:]
        close = rest.rfind(")") if rest.count("(") else rest.find(")")
        if close < 0:
            label, hint = text[:start], rest
        else:
            after = rest[close + 1:].lstrip(";；。 ").strip()
            label, hint = text[:start], rest[:close] + (f"; {after}" if after else "")
    # "Folder for the games, e.g. an SD card's ROMs": what follows the comma is a hint too
    comma = label.find(", ")
    if comma > 0:
        label, hint = label[:comma], label[comma + 2:] + (f"; {hint}" if hint else "")
    return label, hint
# As in the window: Rebuilding a long list on every keystroke would make typing sluggish.
FILTER_DELAY = 0.2
YES_NO = (("dialog.yes", True), ("dialog.no", False))
OK = (("dialog.ok", None),)
# The actions that change or move in the list; a question locks them, as in the window.
_LIST_ACTIONS = {
    "move_cursor", "move_game", "demote", "promote", "swap", "choose_view", "open_filters", "focus_filter", "leave_filter", "proceed",
    "choose_folder", "open_settings", "reanalyze", "credits", "game_view", "toggle_no_game", "report", "to_golden",
    "toggle_compact",
}
# As in the window: Redrawing after every deleted file would slow down large deletions.
DELETE_REDRAW = 0.05

# Terminals that cannot show the block and line characters Textual draws by default. The Linux
# console's fonts have only a few hundred characters; vt100 and dumb terminals know only ASCII.
_ASCII_TERMS = ("linux", "vt100", "vt102", "vt220", "dumb")
# Instead of ▐●▌, the question's ●, the tree's lines and arrows, and the bars of the progress bar.
ASCII_RADIO = ("(", "*", ")")
ASCII_DOT = "*"
ASCII_TREE_LINES = ("  ", "| ", "`-", "|-")
ASCII_TREE_ICONS = ("+ ", "- ")


def _shown_key(key: str) -> str:
    """A folder key as the overview shows it: "+Backup|A2600" as "Backup: A2600" (Merkliste 77)."""
    from workbench_db import shown_key

    return shown_key(key)


def wants_ascii(environ=os.environ) -> bool:
    """True on the Linux console and similar terminals, or when the locale names another charset.

    A locale such as "de_DE.ISO-8859-1" or "en_US" (whose charset is Latin-1) cannot show UTF-8.
    "C", "POSIX" or none at all says nothing: Python then uses UTF-8 itself, and so do most
    terminals today; --ascii forces it where that is wrong.

    When the locale named in LANG is not installed, Python sets LC_CTYPE to C.UTF-8 itself at
    startup (PEP 538). That says nothing about the terminal either, so LANG decides then.
    """
    if environ.get("TERM", "") in _ASCII_TERMS:
        return True
    lc_ctype = environ.get("LC_CTYPE") or ""
    if not environ.get("LC_ALL") and lc_ctype.lower().replace("-", "") == "c.utf8" and environ.get("LANG"):
        lc_ctype = ""  # very likely set by Python itself, see above
    locale_name = environ.get("LC_ALL") or lc_ctype or environ.get("LANG") or ""
    if locale_name in ("", "C", "POSIX"):
        return False
    return "utf8" not in locale_name.lower().replace("-", "").replace("_", "")


def prepare_colors(colors: str = "auto", environ=os.environ) -> None:
    """Terminals that only call themselves "xterm" (MobaXterm and PuTTY over SSH, as screen and tmux) show 256 colors
    all the same, but the libraries then take 16 (Merkliste 213). colors: "16" and "256" say it by hand (--colors)."""
    term = environ.get("TERM", "")
    if colors == "16":
        environ.pop("COLORTERM", None)
        if term != "linux":
            environ["TERM"] = "xterm"
    elif colors == "256" or term in ("xterm", "screen", "tmux"):
        environ["TERM"] = f"{term}-256color" if term in ("xterm", "screen", "tmux") else \
            term if term.endswith("256color") else "xterm-256color"


def wants_16_colors(color_system: str | None, environ=os.environ) -> bool:
    """True where the window's colors would turn into gray or black: 16 colors, or the Linux console.

    Converted to 16 colors, the green rows, the blue selection and the buttons all become the
    same gray, and the dark gray fields become black; the console has only 8 background colors.
    """
    return environ.get("TERM", "") == "linux" or color_system in ("standard", "windows")


class AsciiBar(BarRenderable):
    """The progress bar with "=" instead of line characters."""

    HALF_BAR_LEFT = "-"
    BAR = "="
    HALF_BAR_RIGHT = "-"


class AsciiScrollBarRender(ScrollBarRender):
    """Scroll bars of plain colored spaces, without the partial block characters at their ends."""

    VERTICAL_BARS = [" "] * 8
    HORIZONTAL_BARS = [" "] * 8


class DotSwitch(Checkbox):
    """A switch with the red dot of the views instead of a check mark (Hide empty)."""

    BUTTON_INNER = "●"


def _plain_radio(button: RadioButton) -> RadioButton:
    button.BUTTON_LEFT, button.BUTTON_INNER, button.BUTTON_RIGHT = ASCII_RADIO
    return button


def _game_of(key: str) -> int | None:
    """Returns the game number of a row key such as g3, g3k or g3f5; None for the empty rows between games."""
    if not key.startswith("g"):
        return None
    digits = ""
    for char in key[1:]:
        if not char.isdigit():
            break
        digits += char
    return int(digits) if digits else None


class DashLine:
    """A cell of a game's title row: its text, then "-" up to the right end of the column.

    The table measures it by its text alone, so the line never widens a column; it is drawn in
    the width the column has. str() gives the text, as for the other cells.
    """

    def __init__(self, text: str = "", right: bool = False):
        self.text = text
        self.right = right  # the dashes before the text: rating, players and year stand right-aligned

    def __str__(self) -> str:
        return self.text.strip()

    def __rich_measure__(self, console, options) -> Measurement:
        width = cell_len(self.text)
        return Measurement(width, width)

    def __rich_console__(self, console, options):
        width = options.max_width
        if cell_len(self.text) <= width or options.no_wrap:
            dashes = "-" * max(0, width - cell_len(self.text))
            line = Text(dashes if self.right else self.text, style="bold", no_wrap=True, overflow="crop")
            line.append(self.text if self.right else dashes, style="bold")
            line.truncate(width)
            yield line
            return
        # Too long for its column (a narrow terminal): wrapped, the dashes after the last line.
        lines = Text(self.text.rstrip(), style="bold").wrap(console, width - 1)
        for number, line in enumerate(lines):
            line = Text(" ", style="bold") + line if number else line
            if number == len(lines) - 1:
                line.append(" " + "-" * max(0, width - cell_len(line.plain) - 1), style="bold")
            line.truncate(width)
            yield line


# In a narrow terminal: the least the note and the file column keep (see GameTable.column_layout).
_NOTE_MIN = 24
_FILE_MIN = 24
# Only for measuring when wrapping file names; it never prints.
_MEASURE = Console(width=200, file=open(os.devnull, "w", encoding="utf-8"), color_system=None)


def _hanging(cell: Text, width: int) -> Text:
    """A cell of the file column wrapped to its width, further lines below the name, not at the edge.

    "     + Super Mario World (Europe) (Beta).sfc " in 24 cells becomes
    "     + Super Mario World" and "       (Europe) (Beta).sfc".
    """
    plain = cell.plain.rstrip()
    if cell_len(plain) < width:
        return cell
    body = plain.lstrip()
    lead = len(plain) - len(body)
    if body[:2] in ("+ ", "- "):  # a file: continue below the name
        lead += 4 if body[2:4] in ("✓ ", "v ", "  ") else 2  # with the mark of a verified one before it
    prefix, name = plain[:lead], plain[lead:]
    room = max(8, width - lead - 1)
    lines = Text(name).wrap(_MEASURE, room)
    wrapped = "\n".join((prefix if number == 0 else " " * lead) + line.plain.rstrip()
                        for number, line in enumerate(lines))
    return Text(wrapped + " ", style=cell.style)


def _cell(text: str, **options) -> Text:
    """A cell with one space on each side: the table has no padding of its own (see GameTable)."""
    return Text(f" {text} ", **options)


def _call_analyze(analyze, directory, progress, rescan: bool, full: bool = False):
    """Passes rescan and full only to an analysis that knows them (tests hand in simpler ones)."""
    import inspect

    try:
        parameters = inspect.signature(analyze).parameters
    except (TypeError, ValueError):
        parameters = {}
    options = {name: value for name, value in (("rescan", rescan), ("full", full)) if name in parameters}
    return analyze(directory, progress, **options)


class Table(DataTable):
    """A table whose highlighted row is black on light blue with 16 colors, whatever color its cells have: many
    terminals show the 16 colors in shades of their own, and nothing light can be read on MobaXterm's blue. Not
    bold either: bold black is gray in many of them (Merkliste 210)."""

    MARK = (0, 170, 170)  # #00aaaa, as in the CSS

    def _render_cell(self, *args, **kwargs):
        lines = super()._render_cell(*args, **kwargs)
        if not getattr(self.app, "colors16", False):
            return lines

        def marked(segment: Segment) -> bool:
            back = segment.style.bgcolor if segment.style is not None else None
            return back is not None and tuple(back.get_truecolor()) == self.MARK

        plain = Style(color="#000000", bold=False)
        # In place: the table keeps this very list and adds lines to it when a neighbour in the row wraps.
        for line in lines:
            line[:] = [Segment(segment.text, segment.style + plain, segment.control) if marked(segment) else segment
                       for segment in line]
        return lines


class GameTable(Table):
    """The game list: one cursor row plus a selection of several rows, as in the window's list.

    The table's own Up/Down would stop on the empty rows between the games and know no Shift,
    so the app moves the cursor itself.

    It has no cell padding: the table would fill it with spaces, which would break the dashed
    line of a game's title row. The cells carry their own spaces instead (_cell), and the last
    column reaches the right edge (see column_layout).
    """

    COMPONENT_CLASSES = DataTable.COMPONENT_CLASSES | {
        "datatable--selected", "datatable--moved",
    }
    BINDINGS = [
        Binding("up", "app.move_cursor(-1, False)", show=False),
        Binding("down", "app.move_cursor(1, False)", show=False),
        Binding("shift+up", "app.move_cursor(-1, True)", show=False),
        Binding("shift+down", "app.move_cursor(1, True)", show=False),
        Binding("enter", "app.game_view", show=False),  # the game view (formerly i); the cleanup is on F12
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, cell_padding=0, **kwargs)
        self.selected: set[str] = set()
        self.moved: set[str] = set()
        self.natural = (0, 0, 0)  # the widths file, size and note would need without wrapping
        self.title_width = 0  # the columns at the right edge (name, genre from the gamelist.xml) together
        self.extra_widths: dict[str, int] = {}  # their widths, by column key
        self.columns_layout = None  # (file, size, note, wrap) as the rows were added

    def available_width(self) -> int:
        """The width for the columns: without a vertical scroll bar, if one is shown.

        When the scroll bar appears or goes, the app lays the list out again (list_resized).
        """
        return max(0, self.scrollable_content_region.width - self.title_width)

    def column_layout(self) -> tuple[int, int, int, bool]:
        """Widths of file, size and note, and whether long names and notes wrap.

        Wide enough: one row per file, and the note column reaches the right edge. Too narrow
        (often 80 columns, as in PuTTY): the note column gets at least a third, never less than
        24 cells, and long file names and notes wrap in their column, so that nothing disappears
        off the right edge.
        """
        file, size, note = self.natural
        available = self.available_width()
        if not available or file + size + note <= available:
            return file, size, max(note, available - file - size), False
        note_width = min(note, max(_NOTE_MIN, available // 3))
        file_width = min(file, max(_FILE_MIN, available - size - note_width))
        note_width = max(note_width, available - size - file_width)
        return file_width, size, note_width, file_width < file or note_width < note

    def apply_layout(self, layout: tuple[int, int, int, bool]) -> None:
        """Sets the column widths before rows are added: their heights depend on them."""
        for key, width in (*zip(("file", "size", "note"), layout[:3]), *self.extra_widths.items()):
            column = self.columns.get(ColumnKey(key))
            if column is not None:
                column.auto_width = False
                column.width = max(1, width)
        self.columns_layout = layout
        self._require_update_dimensions = True

    def on_resize(self, event) -> None:
        self.call_after_refresh(self.app.list_resized)

    def set_selection(self, keys) -> None:
        self.selected = set(keys)
        self._clear_caches()
        self.refresh()

    def set_moved(self, keys) -> None:
        """The files moved by hand; they are brown, as in the window.

        Unlike the window, the games are not striped: the user prefers a black background.
        """
        self.moved = set(keys)
        self._clear_caches()
        self.refresh()

    def _select_cursor_row(self, skip_empty: bool = True) -> None:
        """A click or a key of the table itself selects only the row under the cursor.

        A key that lands on an empty row between two games moves on to the game below it, so
        that something stays selected; a click on an empty row selects nothing.
        """
        if self.row_count:
            key = self.ordered_rows[self.cursor_row].key.value
            if skip_empty and _game_of(key) is None and self.cursor_row + 1 < self.row_count:
                self.move_cursor(row=self.cursor_row + 1)
            key = self.ordered_rows[self.cursor_row].key.value
            self.set_selection({key} if _game_of(key) is not None else ())

    async def _on_click(self, event) -> None:
        await super()._on_click(event)
        self._select_cursor_row(skip_empty=False)

    def action_page_up(self) -> None:
        super().action_page_up()
        self._select_cursor_row()

    def action_page_down(self) -> None:
        super().action_page_down()
        self._select_cursor_row()

    def action_scroll_top(self) -> None:
        super().action_scroll_top()
        self._select_cursor_row()

    def action_scroll_bottom(self) -> None:
        super().action_scroll_bottom()
        self._select_cursor_row()

    def action_scroll_home(self) -> None:
        super().action_scroll_home()
        self._select_cursor_row()

    def action_scroll_end(self) -> None:
        super().action_scroll_end()
        self._select_cursor_row()

    def _get_row_style(self, row_index: int, base_style):
        style = super()._get_row_style(row_index, base_style)
        if 0 <= row_index < self.row_count:
            key = self.ordered_rows[row_index].key.value
            if key in self.moved:
                style += self.get_component_styles("datatable--moved").rich_style
            if key in self.selected:
                style += self.get_component_styles("datatable--selected").rich_style
        return style


class FilterInput(Input):
    """The filter field. Letters typed here stay here, so a "d" or "p" never changes a mark.

    Textual hands each key to the widget that has the focus when the key arrives. Keys typed fast
    (or pasted, or sent by tmux) can therefore wait here while an earlier Enter leaves the field.
    So the field itself handles the keys that leave it, in the order they were typed, and passes
    the keys that come after them on to where the focus is now.
    """

    BINDINGS = [Binding("ctrl+f", "select_all", show=False)]
    # key -> whether leaving also clears the filter
    _LEAVE_KEYS = {"enter": False, "down": False, "tab": False, "shift+tab": False, "escape": True}

    async def _on_key(self, event: events.Key) -> None:
        app = self.app
        if app.focused is not self:  # typed ahead, before an Enter or Esc above it had left the field
            event.stop()
            event.prevent_default()
            # As App.on_event does with a new key: priority bindings first (a "/" comes back here),
            # then the widget that has the focus now.
            if not await app._check_bindings(event.key, priority=True):
                (app.focused or app.screen)._forward_event(events.Key(event.key, event.character))
            return
        if event.key in self._LEAVE_KEYS:
            event.stop()
            event.prevent_default()
            place = self.screen if isinstance(self.screen, PlatformFilter) else self.app
            place.action_leave_filter(self._LEAVE_KEYS[event.key])
            return
        await super()._on_key(event)


def _plain(app, text: str) -> str:
    """The signs of the way in a terminal that shows only ASCII."""
    if not getattr(app, "ascii", False):
        return text
    for sign, plain in ((" · ", ", "), ("›", ">"), ("▶", ">"), ("▌", "|"), ("\u202f", ".")):
        text = text.replace(sign, plain)
    return text


def _with_key(text: str, key: str) -> str:
    """A button's text with the key that does the same, as in the window."""
    return f"{text}  {key}"


class _ClosesOnce:
    """A page closes only while it is on top. Two clicks close behind each other both reach it: the second one would
    close the page below, or end the program if there is none (Merkliste 227)."""

    def dismiss(self, result=None):
        return super().dismiss(result) if self.is_active else None


class Page(_ClosesOnce, Screen):
    """A page of the program."""


class FormPage(Page):
    """A page with fields to fill in. The way stays on top of it as on every other page (Merkliste 330); a click on it
    leaves the form, and asks first if something was typed. The app opens it with push_form."""

    SAVES = True  # whether the question offers to save
    UNSAVED = None  # what dismiss() hands over without saving
    UNSAVED_TEXT = "form.unsaved"
    then = None  # what follows once the form is closed

    def station(self) -> str:
        """The station of the page the form was opened from."""
        below = (screen for screen in reversed(self.app.screen_stack) if not isinstance(screen, FormPage))
        return next((screen.station() for screen in below if hasattr(screen, "station")), workbench_way.COLLECTION)

    def changed(self) -> bool:
        return False

    def leave(self, then) -> None:
        """Closes the form, then then(); it stays open if the user wants to go on or a value is wrong."""
        def answered(answer) -> None:
            if answer == "save":
                self._close(self.action_save, then)
            elif answer == "discard":
                self._close(lambda: self.dismiss(self.UNSAVED), then)

        if not self.changed():
            self._close(self.action_cancel, then)
            return
        save = [("profile.save", "save")] if self.SAVES else []
        self.app.ask("question", tr(self.UNSAVED_TEXT + "_title"), tr(self.UNSAVED_TEXT),
                     [*save, ("profile.discard", "discard"), ("profile.keep_editing", None)],
                     "save" if self.SAVES else None, answered)

    def _close(self, close, then) -> None:
        self.then = then
        close()
        if self in self.app.screen_stack:
            self.then = None


class Dialog(_ClosesOnce, ModalScreen):
    """A question or a menu over a page."""


class Station(Static):
    """One station of the way; a click leads there."""

    def __init__(self, station: str):
        super().__init__("", id=f"way-{station}", classes="way-station", markup=False)
        self.station = station

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.app.go_station(self.station)


class WayRow(Horizontal):
    """The way on top of the page: Collection, Golden Copy, Devices, three fields side by side with the most
    important number below each name, the current one filled with its color (as the window, projekte.md P6 and
    Merkliste 212). A low terminal keeps it to one line; if that is narrow too, the numbers of the others go."""

    LOW = 24  # lines of a terminal below which every line counts for the list

    def __init__(self, active: str):
        super().__init__(id="way")
        self.active = active
        self.details = dict.fromkeys(workbench_way.STATIONS, "")

    def compose(self) -> ComposeResult:
        for index, station in enumerate(workbench_way.STATIONS):
            if index:
                yield Static(_plain(self.app, "▶"), classes="way-arrow", markup=False)
            yield Station(station)

    def on_mount(self) -> None:
        self.show(self.active)

    def on_resize(self, _event) -> None:
        self.draw()

    def show(self, active: str) -> None:
        self.active = active
        self.details = {station: _plain(self.app, text) for station, text in self.app.way_details().items()}
        self.draw()

    def draw(self) -> None:
        two = self.app.size.height >= self.LOW and any(self.details.values())
        self.styles.height = 2 if two else 1
        self.set_class(two, "-two")
        if two:
            self._draw_two()
        else:
            self._draw_one()

    def _draw_two(self) -> None:
        titles = {station: _plain(self.app, workbench_way.title(station)) for station in workbench_way.STATIONS}
        few = getattr(self.app, "colors16", False)
        colors, bar = _WAY_16 if few else _WAY, _plain(self.app, "▌")
        need = {station: max(cell_len(title), cell_len(self.details[station])) + 2 for station, title in titles.items()}
        room = max((self.size.width or 80) - 6, 3)  # three columns for each arrow
        widths = dict.fromkeys(titles, room // 3)  # equal, so that nothing moves when a number changes
        if max(need.values()) > room // 3 and sum(need.values()) <= room:
            widths = {station: width + (room - sum(need.values())) // 3 for station, width in need.items()}
        for station, title in titles.items():
            widget = self.query_one(f"#way-{station}", Station)
            chosen = station == self.active
            text = Text(no_wrap=True, overflow="crop" if getattr(self.app, "ascii", False) else "ellipsis")
            for line, part in enumerate((title, self.details[station])):
                text.append("\n" if line else "")
                text.append(" " if chosen else bar, style="" if chosen else colors[station])
                if chosen:  # black: bold would turn it into gray in many terminals with 16 colors (Merkliste 210)
                    text.append(part, style="" if line or few else "bold")
                else:
                    text.append(part, style="#aaaaaa" if line else f"bold {colors[station]}")
            widget.styles.width = widths[station]
            widget.set_class(chosen, "-active")
            widget.update(text)

    def _draw_one(self) -> None:
        titles = {station: _plain(self.app, workbench_way.title(station)) for station in workbench_way.STATIONS}
        room = self.size.width or 10_000

        def width(shown) -> int:  # two spaces around each station, three for each arrow
            return 6 + sum(cell_len(title) + 2 + (cell_len(self.details[station]) + 2
                                                  if station in shown and self.details[station] else 0)
                           for station, title in titles.items())

        shown = next((shown for shown in (workbench_way.STATIONS, (self.active,)) if width(shown) <= room), ())
        colors = _WAY_16 if getattr(self.app, "colors16", False) else _WAY
        for station, title in titles.items():
            widget = self.query_one(f"#way-{station}", Station)
            chosen = station == self.active
            bold = "" if colors is _WAY_16 else "bold"
            text = Text(title, style=bold if chosen else f"bold {colors[station]}")
            if station in shown and self.details[station]:
                text.append("  " + self.details[station], style="not bold" if chosen else "not bold #aaaaaa")
            widget.styles.width = "auto"
            widget.set_class(chosen, "-active")
            widget.update(text)


def page_top(app, station: str) -> ComposeResult:
    """What stands on top of every page: the program with the folder, and the way (Merkliste 226)."""
    with Horizontal(id="title-row"):
        yield Static(APP_NAME, id="title")
        if station == workbench_way.COLLECTION:
            yield Static(_plain(app, program_version()), id="version", markup=False)
        yield Static(app._folder_text(), id="folder", markup=False)
    yield WayRow(station)


_WAY = {workbench_way.COLLECTION: "#3fb950", workbench_way.GOLDEN: "#e3b341", workbench_way.DEVICES: "#58a6ff"}
_WAY_16 = {workbench_way.COLLECTION: "#00aa00", workbench_way.GOLDEN: "#aa5500", workbench_way.DEVICES: "#00aaaa"}


class PlatformFilter:
    """The filter of the overview and of the golden copy's page (Merkliste 143): / goes into the field, Enter back
    to the table, Esc clears it. The app keeps the text (FILTER_STORE) while the screen is away."""

    FILTER_STORE = ""  # the app's attribute
    FILTER_TABLE = ""
    FILTER_HINT = ""  # the grey words in the empty field
    PLACE = ""  # whose filters of the app: "overview" or "golden"

    @property
    def filters(self) -> workbench_filter.Filters:
        return self.app.filters[self.PLACE]

    @property
    def pattern(self) -> str:
        return getattr(self.app, self.FILTER_STORE)

    def filter_row(self) -> ComposeResult:
        with Horizontal(id="platform-filter-row"):
            yield FilterInput(self.pattern, placeholder=self._filter_hint(), id="platform-filter",
                              select_on_focus=True)
            yield Static("/", classes="filter-key", markup=False)
            yield _filter_button()
        yield Static("", classes="filter-line", markup=False)

    def _filter_hint(self) -> str:
        return tr(self.FILTER_HINT, platform=getattr(getattr(self, "page", None), "name", ""))

    def filters_changed(self) -> None:
        self.refill()

    def clear_filters(self) -> bool:
        """Esc after the search: all rows again; False if no filter was set."""
        if not self.filters:
            return False
        self.filters.clear()
        self.filters_changed()
        return True

    def filter_focused(self) -> bool:
        return isinstance(self.focused, FilterInput)

    def action_focus_filter(self) -> None:
        field = self.query_one("#platform-filter", FilterInput)
        self.set_focus(field)
        field.select_all()

    def action_leave_filter(self, clear: bool = False) -> None:
        field = self.query_one("#platform-filter", FilterInput)
        if clear:
            field.value = ""
        self._apply_filter(field.value)
        self.set_focus(self.query_one(self.FILTER_TABLE, DataTable))

    def on_input_changed(self, event: Input.Changed) -> None:
        event.stop()
        self._apply_filter(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.action_leave_filter()

    def _apply_filter(self, text: str) -> None:
        if text != self.pattern:
            setattr(self.app, self.FILTER_STORE, text)
            self.refill()


def _platform_heading(row) -> str:
    from workbench_db import platform_heading

    return platform_heading(row)


def _filter_button() -> Button:
    button = Button(_with_key(tr("filter.title"), "L"), id="filters", compact=True)
    button.can_focus = False  # the keys stay with the table
    return button


def _show_filters(page, filters) -> None:
    """The line below the search: what is chosen, in yellow; without a filter it is not there."""
    text = workbench_filter.chosen_text(filters)
    for line in page.query(".filter-line"):
        line.update(_plain(page.app, text))
        line.display = bool(text)
    for button in page.query("#filters"):
        button.set_class(bool(text), "-set")


def _cursor_key(table: DataTable) -> str | None:
    """The key of the row the cursor stands on."""
    if not table.row_count:
        return None
    return table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value


def _found_title(page, title: str, indent: str, style: str = "") -> Text:
    """A found game's name, cut where it would push the numbers out of the terminal."""
    limit = page._TITLE_WIDTH
    title = _plain(page.app, title)
    if cell_len(title) > limit:
        title = set_cell_size(title, limit - 3).rstrip() + "..."
    return _padded(indent + title, style=style)


class _QuestionScroll(VerticalScroll):
    """The text of a long question: scrolls with the mouse wheel, but Tab only moves between the buttons."""

    can_focus = False


class QuestionScreen(Dialog):
    """A question or message over the list, with buttons in the program's language.

    buttons: (text key, value) pairs. The button with the value default has the focus, Enter presses
    it, and Esc chooses the last button (No or OK), as in the window. Left and Right move between them.

    The screen keeps the chosen button itself (self.choice) instead of relying on the focus alone:
    keys typed right after the question was asked can arrive before the focus has moved.
    """

    BINDINGS = [
        Binding("escape", "answer_last", show=False),
        Binding("left", "move(-1)", show=False),
        Binding("right", "move(1)", show=False),
        Binding("enter", "answer_chosen", show=False),
    ]

    def __init__(self, kind: str, title: str, message: str, buttons, default=None):
        super().__init__(classes=f"kind-{kind}")
        self.kind = kind
        self.title_text = title
        self.message = message
        from translations import label

        self.labels = [label(key) for key, _value in buttons]
        self.values = [value for _key, value in buttons]
        self.default_index = self.values.index(default) if default in self.values else 0
        self.choice = self.default_index

    def compose(self) -> ComposeResult:
        with Vertical(id="question"):
            with Horizontal(id="question-head"):
                yield Static(ASCII_DOT if getattr(self.app, "ascii", False) else "●", id="question-dot")
                yield Static(self.title_text, id="question-title", markup=False)
            with _QuestionScroll(id="question-scroll"):  # a long text scrolls; the buttons stay visible
                yield Static(self.message, id="question-text", markup=False)
            with Vertical(id="question-buttons"):  # many target systems go on on a further line
                for row in self.button_rows(self.labels, self.width_for(self.message, self.app.size.width)):
                    with Horizontal(classes="question-row"):
                        for index in row:
                            yield Button(self.labels[index], id=f"answer-{index}", compact=True)

    @staticmethod
    def button_rows(labels, width: int) -> list[list[int]]:
        """Which buttons stand on which line: border, padding and margin take 8 of the question's columns, a
        button is two wider than its words (at least 8) and has two behind it."""
        rows, used = [[]], 0
        for index, label in enumerate(labels):
            size = max(cell_len(label) + 2, 8)
            if rows[-1] and used + size > width - 8:
                rows.append([])
                used = 0
            rows[-1].append(index)
            used += size + 2
        return rows

    def on_mount(self) -> None:
        app = self.app
        if getattr(app, "ascii", False) or getattr(app, "colors16", False):
            # "tall" is drawn with block characters; the color follows the kind, as the dot does.
            red = self.kind in ("warning", "error")
            if getattr(app, "colors16", False):
                color = "#ff5555" if red else "#00aa00"  # two of the 16 standard colors
            else:
                color = "#e5383b" if red else "#1a7f37"
            self.query_one("#question").styles.border = ("ascii" if getattr(app, "ascii", False) else "tall", color)
        self.query_one("#question").styles.width = self.width_for(self.message, app.size.width)
        self._focus_choice()

    QUESTION_WIDTH, QUESTION_MAX = 72, 110  # the usual width; a long question grows up to the second

    @classmethod
    def width_for(cls, message: str, screen_width: int) -> int:
        """A long line (a path, the dry run of an export) widens the question, up to 110 columns and never
        beyond the terminal, so that it does not break in the middle of a word (Merkliste 101). Border,
        padding, margins and the scroll bar take 12 columns."""
        longest = max((len(line) for line in message.splitlines()), default=0)
        limit = max(cls.QUESTION_WIDTH, min(cls.QUESTION_MAX, screen_width - 4))
        return min(max(cls.QUESTION_WIDTH, longest + 12), limit)

    def _focus_choice(self) -> None:
        buttons = list(self.query(Button))
        if buttons:  # None while the program is just ending.
            self.set_focus(buttons[self.choice])  # at once, unlike focus()

    def on_descendant_focus(self, event) -> None:
        """Tab or a click may also move the focus; the chosen button follows it."""
        widget_id = getattr(event.widget, "id", None) or ""
        if widget_id.startswith("answer-"):
            self.choice = int(widget_id.removeprefix("answer-"))

    def action_move(self, step: int) -> None:
        self.choice = max(0, min(len(self.values) - 1, self.choice + step))
        self._focus_choice()

    def action_answer_chosen(self) -> None:
        self._answer(self.values[self.choice])

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self._answer(self.values[int(event.button.id.removeprefix("answer-"))])

    def action_answer_last(self) -> None:
        self._answer(self.values[-1])

    def _answer(self, value) -> None:
        """Only the first answer counts: an Enter typed twice must not answer the next question too."""
        if self.is_current:
            self.dismiss(value)


class MenuScreen(Dialog):
    """More: what a page needs less often, each with its key; Enter or a click does it, Esc closes the menu."""

    BINDINGS = [Binding("escape,q", "close", show=False)]

    def __init__(self, entries):
        super().__init__()
        self.entries = entries  # (text, key, what it does[, whether it can be chosen, tooltip])

    def compose(self) -> ComposeResult:
        width = max(cell_len(text) for text, *_rest in self.entries)
        lines = [text + " " * (width - cell_len(text)) + "   " + key for text, key, *_rest in self.entries]
        menu = OptionList(*(Option(Text(line), disabled=not all(entry[3:4]))
                            for line, entry in zip(lines, self.entries)), id="menu")
        menu.styles.width = max(cell_len(line) for line in lines) + 6
        yield menu

    def on_mouse_move(self, event) -> None:
        """The tooltip of the entry below the mouse, also of one that cannot be chosen."""
        index = event.style.meta.get("option")
        tip = self.entries[index][4] if index is not None and len(self.entries[index]) > 4 else None
        menu = self.query_one("#menu", OptionList)
        if menu.tooltip != tip:
            menu.tooltip = tip

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        self.dismiss(event.option_index)

    def action_close(self) -> None:
        self.dismiss(None)

    action_answer_last = action_close  # Ctrl+Q, as with a question


class NameScreen(QuestionScreen):
    """A question with a text field below it; dismiss() hands the text for OK, None for Cancel.

    Enter in the field means OK, Esc means Cancel."""

    def __init__(self, title: str, message: str, text: str):
        super().__init__("question", title, message, (("dialog.ok", True), ("settings.cancel", False)), True)
        self.text = text

    def compose(self) -> ComposeResult:
        with Vertical(id="question"):
            with Horizontal(id="question-head"):
                yield Static(ASCII_DOT if getattr(self.app, "ascii", False) else "●", id="question-dot")
                yield Static(self.title_text, id="question-title", markup=False)
            yield Static(self.message, id="question-text", markup=False)
            yield Input(self.text, id="question-input")
            with Horizontal(id="question-buttons"):
                for index, label in enumerate(self.labels):
                    yield Button(label, id=f"answer-{index}", compact=True)

    def _focus_choice(self) -> None:
        field = self.query("#question-input")
        if field:
            self.set_focus(field.first())

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._answer(True)

    def _answer(self, value) -> None:
        if self.is_current:
            self.dismiss(self.query_one("#question-input", Input).value if value else None)


class ChoiceScreen(QuestionScreen):
    """A question with check boxes below the text: the steps of the cleanup. dismiss() hands
    (button value, [ticked]); a step without work cannot be ticked. Space ticks, Tab moves."""

    def __init__(self, kind: str, title: str, message: str, buttons, default, choices):
        super().__init__(kind, title, message, buttons, default)
        self.choices = choices

    def compose(self) -> ComposeResult:
        ascii_mode = getattr(self.app, "ascii", False)
        with Vertical(id="question"):
            with Horizontal(id="question-head"):
                yield Static(ASCII_DOT if ascii_mode else "●", id="question-dot")
                yield Static(self.title_text, id="question-title", markup=False)
            many = len(self.choices) > 4
            with _QuestionScroll(id="question-scroll", classes="with-many" if many else ""):
                yield Static(self.message, id="question-text", markup=False)
            boxes = []
            for index, (text, possible, *ticked) in enumerate(self.choices):
                box = DotSwitch(text, ticked[0] if ticked else possible, id=f"choice-{index}", classes="question-choice", compact=True,
                                disabled=not possible)
                boxes.append(_plain_radio(box) if ascii_mode else box)
            if many:
                yield VerticalScroll(*boxes, id="choice-scroll")
            else:
                yield from boxes
            with Horizontal(id="question-buttons"):
                for index, label in enumerate(self.labels):
                    yield Button(label, id=f"answer-{index}", compact=True)

    def ticked(self) -> list[bool]:
        return [self.query_one(f"#choice-{index}", Checkbox).value for index in range(len(self.choices))]

    def _answer(self, value) -> None:
        if self.is_current:
            self.dismiss((value, self.ticked() if value else [False] * len(self.choices)))


def _folder_key(path: Path) -> str:
    """Compares folders as the system does: without case on Windows."""
    return os.path.normcase(os.path.abspath(path))


class FolderTree(Tree):
    """The folders; each one reads its subfolders only when it opens, so that large drives cost nothing."""

    BINDINGS = [
        Binding("enter", "screen.choose", show=False),
        Binding("right", "open_folder", show=False),
        Binding("left", "close_folder", show=False),
    ]

    def action_open_folder(self) -> None:
        node = self.cursor_node
        if node is None or not node.allow_expand:
            return
        if node.is_expanded and node.children:
            self.move_cursor(node.children[0])
        else:
            self.screen.load(node)
            if node.allow_expand:  # A folder without subfolders stays closed.
                node.expand()

    def on_click(self, event) -> None:
        """A double click chooses the folder; on the arrow it only opens or closes it."""
        if getattr(event, "chain", 1) == 2 and not (event.style and event.style.meta.get("toggle")):
            self.call_after_refresh(self._choose_cursor)

    def _choose_cursor(self) -> None:
        node = self.cursor_node
        if node is not None and node.data is not None:
            self.screen.query_one("#folder-path", Input).value = str(node.data["path"])
            self.screen.action_choose()

    def action_close_folder(self) -> None:
        node = self.cursor_node
        if node is None:
            return
        if node.is_expanded and node.children:
            node.collapse()
        elif node.parent is not None and not node.parent.is_root:
            self.move_cursor(node.parent)


class FolderScreen(Page):
    """Chooses the folder in place of the list, as the window does, in the program's language.

    The tree starts at the drives (/ on Linux) and the home folder. dismiss() hands the chosen
    folder to the app, or None after Cancel and Esc.
    """

    BINDINGS = [Binding("escape", "cancel", show=False)]

    def __init__(self, start: Path | None, files=(), title: str | None = None, hint: str | None = None):
        """title and hint say which folder is meant (Merkliste 328)."""
        super().__init__()
        self.files = files  # suffixes: a file with one of them is chosen, no folder
        self.title_text = title or tr("dat.choose_title" if files else "window.choose_folder")
        self.about = hint + "\n" if hint else ""
        self.start = start if start is not None and start.is_dir() else Path.home()

    def compose(self) -> ComposeResult:
        with Horizontal(id="folder-head"):
            yield Static(self.title_text, id="folder-title", markup=False)
            if not self.files:
                yield Button(tr("folder.new"), id="folder-new", compact=True)
            yield Button(tr("dat.choose_file" if self.files else "folder.select"), id="folder-select", compact=True)
            yield Button(tr("settings.cancel"), id="folder-cancel", compact=True)
        with Horizontal(id="folder-path-row"):
            yield Static(tr("folder.path"), id="folder-path-label", markup=False)
            yield Input(id="folder-path")
        yield Static(self.about + tr("dat.choose_hint" if self.files else "folder.tui_hint"), id="folder-hint",
                     markup=False)  # above the list, where one begins
        tree = FolderTree("", id="folder-tree")
        tree.show_root = False
        tree.auto_expand = False
        if getattr(self.app, "ascii", False):
            tree.LINES = {name: ASCII_TREE_LINES for name in Tree.LINES}
            tree.ICON_NODE, tree.ICON_NODE_EXPANDED = ASCII_TREE_ICONS
        yield tree

    def on_mount(self) -> None:
        tree = self.query_one("#folder-tree", FolderTree)
        from workbench_devices import given_folders

        given = given_folders()  # in the container: the rest is the image's own system
        roots = given or list(drives())
        home = Path.home()
        if given:
            if not any(root == self.start or root in self.start.parents for root in given):
                self.start = given[0]
        elif all(_folder_key(home) != _folder_key(root) for root in roots):
            roots.append(home)
        for root in roots:
            self._add(tree.root, root, str(root))
        tree.focus()
        self.reveal(self.start)

    def _add(self, parent, path: Path, label: str):
        return parent.add(Text(label), data={"path": path, "loaded": False}, allow_expand=True)

    def load(self, node) -> None:
        """Reads the subfolders of a folder the first time it opens."""
        data = node.data
        if data is None or data["loaded"]:
            return
        data["loaded"] = True
        for folder in subfolders(data["path"]):
            self._add(node, folder, folder.name)
        for file in files_in(data["path"], self.files) if self.files else ():
            node.add_leaf(Text(file.name), data={"path": file, "loaded": True})
        if not node.children:
            node.allow_expand = False  # no arrow any more

    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        self.load(event.node)

    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted) -> None:
        if event.node.data is not None:
            self.query_one("#folder-path", Input).value = str(event.node.data["path"])

    def reveal(self, path: Path) -> None:
        """Opens the tree down to path and highlights it, as far as the folders exist."""
        tree = self.query_one("#folder-tree", FolderTree)
        path = Path(os.path.abspath(path))
        wanted = [_folder_key(folder) for folder in reversed([path, *path.parents])]
        node, found = tree.root, None
        for key in wanted:
            child = next((child for child in node.children if _folder_key(child.data["path"]) == key), None)
            if child is None:
                if found is None:
                    continue  # not below this root yet: the drive comes first
                break
            found = node = child
            self.load(node)
            node.expand()
        if found is not None:
            self.query_one("#folder-path", Input).value = str(found.data["path"])
            self.call_after_refresh(self._show_folder, found)

    def _show_folder(self, node) -> None:
        """Highlights the folder; first its last subfolder, so that they also come into view if they fit."""
        tree = self.query_one("#folder-tree", FolderTree)
        if node.children:
            tree.scroll_to_node(node.children[-1], animate=False)
        tree.move_cursor(node)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.action_choose()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "folder-select":
            self.action_choose()
        elif event.button.id == "folder-new":
            self.action_new()
        else:
            self.action_cancel()

    def _lost(self, folder: Path) -> bool:
        """In the container: says so if the folder is in none it was given, and nothing can be kept there."""
        from workbench_devices import not_mounted

        lost = not_mounted(folder)
        if lost:
            self.app.show_message("error", tr("window.choose_folder"), tr("repository.not_mounted", folder=folder))
        return lost

    def _create(self, folder: Path) -> bool:
        problem = create_folder(folder)
        if problem:
            self.app.show_message("error", tr("window.choose_folder"), problem)
        return problem is None

    def action_new(self) -> None:
        """New folder...: one in the folder shown; it is chosen then (Merkliste 229)."""
        text = self.query_one("#folder-path", Input).value.strip().strip('"')
        parent = Path(text or ".")
        if not parent.is_absolute() or not parent.is_dir():
            self.app.show_message("error", tr("window.choose_folder"), tr("error.directory_not_found", directory=text))
            return

        if self._lost(parent):
            return

        def named(name) -> None:
            if not (name or "").strip():
                return
            folder = folder_to_create(name, parent)
            if folder is None:
                self.app.show_message("error", tr("window.choose_folder"), tr("rename.invalid", new=name.strip()))
            elif self._create(folder):
                self.reveal(parent)
                node = self._node(parent)
                if node is not None and self._node(folder) is None:
                    self._add(node, folder, folder.name)
                    node.allow_expand = True
                    node.expand()
                self.reveal(folder)
                self.query_one("#folder-tree", FolderTree).focus()

        self.app.push_screen(NameScreen(tr("folder.new").rstrip("."), tr("folder.new_prompt", folder=parent), ""), named)

    def _node(self, path: Path):
        """The tree's node of a folder already read; None if there is none."""
        waiting = list(self.query_one("#folder-tree", FolderTree).root.children)
        while waiting:
            node = waiting.pop()
            if _folder_key(node.data["path"]) == _folder_key(path):
                return node
            waiting += node.children
        return None

    def action_choose(self) -> None:
        """Takes the typed path, which follows the highlighted folder; quotes as in a copied path are dropped."""
        text = self.query_one("#folder-path", Input).value.strip().strip('"')
        folder = Path(text) if text else None
        if self.files:
            if folder is None or not folder.is_file():
                self.app.show_message("info", self.title_text, tr("dat.not_a_file", path=text))
            else:
                self.dismiss(folder)
            return
        if folder is None or not folder.is_dir():
            wanted = folder_to_create(text)
            if wanted is None:
                self.app.show_message("error", tr("window.choose_folder"),
                                      tr("error.directory_not_found", directory=text))
            elif not self._lost(wanted):
                self.app.ask("question", tr("window.choose_folder"), tr("folder.create", folder=wanted),
                             then=lambda yes: self.dismiss(wanted) if yes and self._create(wanted) else None)
            return
        if not self._lost(folder):
            self.dismiss(folder)

    def action_cancel(self) -> None:
        self.dismiss(None)


class SetupScreen(Page):
    """The first page (Merkliste 328): the collection, the place of its game repository and its name, all on one
    page and each with an explanation. What it says about the folders comes from workbench_setup.

    dismiss() hands ("create", roms, place, name) or ("open", folder) to the app, or None after Cancel and Esc.
    """

    BINDINGS = [Binding("escape", "cancel", show=False)]
    _WAIT = 0.4  # seconds after the last typed letter, before the folder is looked at

    def __init__(self, settings_path: Path | None, roms: Path | None = None, place: Path | None = None,
                 name: str | None = None, start: Path | None = None, note: str = ""):
        """start: where the choice of the collection begins (the tutorial's folder); note: a line of the tutorial."""
        import workbench_setup

        super().__init__()
        self.setup, self.settings_path = workbench_setup, settings_path
        self.start, self.note = start, note
        self.first = {"roms": str(roms or ""), "place": str(place or ""), "name": name or ""}
        self._proposed = ("", "")  # the place and the name filled in; what the user typed stays
        self._proposed_for = None  # the collection they belong to
        self._timer = None
        self.checked = {field: workbench_setup.Checked(workbench_setup.EMPTY) for field in ("roms", "place")}

    def compose(self) -> ComposeResult:
        with Horizontal(id="setup-head"):
            yield Static(tr("setup.title"), id="setup-title", markup=False)
            yield Button(tr("setup.existing"), id="setup-existing", compact=True)
            yield Button(tr("settings.cancel"), id="setup-cancel", compact=True)
        with VerticalScroll(id="setup-body") as body:
            body.can_focus = False
            yield Static(tr("setup.intro"), id="setup-intro", markup=False)
            if self.note:
                yield Static(self.note, classes="setup-note -note", markup=False)
            for name in ("roms", "place", "name"):
                yield Static(tr(f"setup.{name}"), classes="setup-question", markup=False)
                yield Static(tr(f"setup.{name}_about"), classes="setup-about", markup=False)
                with Horizontal(classes="setup-row"):
                    yield Input(self.first[name], id=f"setup-{name}", compact=True)
                    if name != "name":
                        yield Button(tr("setup.choose"), id=f"setup-choose-{name}", compact=True)
                if name != "name":
                    yield Static("", id=f"setup-note-{name}", classes="setup-note", markup=False)
                    yield Button(tr("setup.open_this"), id=f"setup-open-{name}", classes="setup-open", compact=True)
        with Horizontal(id="setup-bottom"):
            yield Button(tr("setup.create"), id="setup-create", compact=True)
            yield Static("", id="setup-next", markup=False)

    def on_mount(self) -> None:
        self.check()
        self.focus_missing()

    def _value(self, name: str) -> str:
        return self.query_one(f"#setup-{name}", Input).value.strip().strip('"').strip()

    def on_input_changed(self, event: Input.Changed) -> None:
        """The folders are looked at a moment after the last letter: they may lie on a slow drive."""
        event.stop()
        if event.input.id == "setup-name":
            self._show()
            return
        if self._timer is not None:
            self._timer.stop()
        self._timer = self.set_timer(self._WAIT, self.check)

    def check(self) -> None:
        """Looks at both folders; a usable collection fills in the place and the name, unless they were typed."""
        roms = self.checked["roms"] = self.setup.check_roms(self._value("roms"), self.settings_path)
        if roms.possible:
            place, name = self.setup.proposal(roms.folder)
            if roms.folder != self._proposed_for:  # only for another collection: an emptied field stays empty
                for field, text, before in (("place", str(place), self._proposed[0]),
                                            ("name", name, self._proposed[1])):
                    if self._value(field) in ("", before):
                        self.query_one(f"#setup-{field}", Input).value = text
                self._proposed, self._proposed_for = (str(place), name), roms.folder
        self.checked["place"] = self.setup.check_place(self._value("place"), roms.folder if roms.possible else None)
        self._show()

    def _show(self) -> None:
        for name, checked in self.checked.items():
            note = self.query_one(f"#setup-note-{name}", Static)
            note.update(_plain(self.app, checked.text))
            note.display = bool(checked.text)
            for state in ("good", "note", "bad", "known"):
                note.set_class(checked.state == state, f"-{state}")
            self.query_one(f"#setup-open-{name}").display = checked.repository is not None
        self.query_one("#setup-create", Button).disabled = not self.ready()
        self.query_one("#setup-next", Static).update(tr("setup.after" if self.ready() else "setup.missing"))

    def ready(self) -> bool:
        return all(checked.possible for checked in self.checked.values()) and bool(self._value("name"))

    def focus_missing(self) -> None:
        name = next((name for name in ("roms", "place") if not self.checked[name].possible), "name")
        self.query_one(f"#setup-{name}", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.create()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        ident = event.button.id
        if ident == "setup-create":
            self.create()
        elif ident == "setup-existing":
            self.choose_existing()
        elif ident == "setup-cancel":
            self.action_cancel()
        elif ident.startswith("setup-choose-"):
            self.choose(ident.removeprefix("setup-choose-"))
        elif ident.startswith("setup-open-"):
            self.dismiss(("open", self.checked[ident.removeprefix("setup-open-")].repository))

    def _start(self, name: str) -> Path | None:
        """The typed folder or the nearest one of it that exists."""
        text = self._value(name)
        folder = Path(text) if text else None
        while folder is not None and not folder.is_dir():
            folder = folder.parent if folder.parent != folder else None
        return folder

    def _choose(self, start: Path | None, kind: str, chosen) -> None:
        self.app.push_screen(FolderScreen(start, title=tr(f"setup.choose_{kind}"), hint=tr(f"setup.{kind}_hint")),
                             chosen)

    def choose(self, name: str) -> None:
        def chosen(folder) -> None:
            if folder is not None:
                self.query_one(f"#setup-{name}", Input).value = str(folder)
                self.check()
            self.focus_missing()

        self._choose(self._start(name) or (self._start("roms") if name == "place" else self.start), name, chosen)

    def choose_existing(self) -> None:
        def chosen(folder) -> None:
            if folder is None:
                self.focus_missing()
            elif self.setup.is_openable(folder):
                self.dismiss(("open", folder))
            else:
                self.app.show_message("info", tr("setup.choose_existing"), tr("setup.no_repository", folder=folder),
                                      then=lambda _answer: self.choose_existing())

        self._choose(self._start("place"), "existing", chosen)

    def create(self) -> None:
        self.check()  # as the folders are now
        if self.ready():
            self.dismiss(("create", self.checked["roms"].folder, self.checked["place"].folder, self._value("name")))
        else:
            self.focus_missing()

    def action_cancel(self) -> None:
        self.dismiss(None)


class OverviewScreen(PlatformFilter, Page):
    """The collection: one row per platform folder, as in the window. The start page.

    dismiss() hands (platform, rescan, full) to the app, or "folder" for the folder choice.
    """

    BINDINGS = [
        Binding("escape,q", "escape", show=False),
        Binding("enter", "open", show=False, priority=True),
        Binding("r,R,f5", "scan", show=False),
        Binding("j,J", "merge", show=False),
        Binding("f2", "rename", show=False),
        Binding("t,T", "system", show=False),
        Binding("l,L", "app.open_filters", show=False),
        Binding("v,V", "normalize", show=False),
        Binding("a,A", "scan_all", show=False),
        Binding("f12", "cleanup_all", show=False),
        Binding("d,D", "scan_menu(True)", show=False),
        Binding("h,H", "toggle_hide_empty", show=False),
        Binding("n,N", "toggle_no_games", show=False),
        Binding("g,G", "golden_view", show=False),
        Binding("f,F", "folder", show=False),
        Binding("s,S", "settings", show=False),
    ]
    TOTAL = "*total*"
    LINE = "*line*"
    FILTER_STORE, FILTER_TABLE = "_platform_pattern", "#overview-table"
    FILTER_HINT = "way.search_overview"
    PLACE = "overview"

    def refill(self) -> None:
        """Something else is typed: the cursor goes to the first game found, unless a platform's name was meant."""
        self._fill()
        if not self.found.games:
            return
        table = self.query_one("#overview-table", DataTable)
        keys = [key.value for key in table.rows]
        shown = [key for key in keys if key in self.rows]
        named = set(shown) - self._for_games if self.pattern.strip() else set()
        row = None if self.selected() in named else workbench_search.first_row(self.found, shown, named.__contains__)
        if row in keys:
            table.move_cursor(row=keys.index(row))

    def __init__(self, root: Path, rows, message: str | None = None):
        super().__init__()
        self.message = message  # shown instead of the counts, for example after scanning all
        self.root_folder = root
        self.rows = {row.folder: row for row in rows}
        self.scanning = False
        self.merge_source = None  # j: the platform to merge, until j on the target
        self.games = workbench_search.CollectionSearch(root)
        self.found = workbench_search.Found()  # the games the search shows below their platforms (P4)
        self._shown_games: dict = {}  # the rows of these games -> game
        self.select_after = None  # the platform the cursor starts on (a renamed one, say)
        self.kept: set = set()  # folders n just hid: they stay in sight while the page is open (Merkliste 230)

    def compose(self) -> ComposeResult:
        yield from page_top(self.app, workbench_way.COLLECTION)  # as on every other page (Merkliste 105)
        yield from self.filter_row()
        with Horizontal(id="overview-head"):
            yield Static(tr("overview.title"), id="overview-title", markup=False)
            with Horizontal(id="overview-buttons"):
                yield Button(tr("overview.open"), id="overview-open", compact=True)
                yield Button(tr("overview.scan"), id="overview-scan", compact=True)
                yield Button(tr("way.more"), id="overview-more", compact=True)
                yield Button("", id="overview-next", compact=True)
                switch = DotSwitch(tr("overview.hide_empty"), load_hide_empty(self.app.settings_path),
                                   id="overview-hide", compact=True)
                yield _plain_radio(switch) if getattr(self.app, "ascii", False) else switch
                yield Button(tr("settings.cancel"), id="overview-cancel", compact=True)
        # No padding of its own: every cell carries a space on either side, so that the first heading line
        # can run on from one column into the next (Delete and Metadata above two columns each).
        yield Table(id="overview-table", cursor_type="row", zebra_stripes=False, cell_padding=0)
        yield ShortKeys("overview", id="overview-keys")
        yield Static("", id="overview-status", markup=False)
        yield ProgressBar(id="overview-progress", show_eta=False)

    def on_mount(self) -> None:
        from workbench_db import column_text

        self.sort_column, self.sort_descending = load_overview_sort(self.app.settings_path)
        table = self.query_one("#overview-table", DataTable)
        table.header_height = 2  # the first line names what two columns share: Delete, Metadata
        table.add_column(tr("overview.platform"), key="platform")
        for column in (*self._NUMBERS, "last_scan", "state", "golden"):
            table.add_column(column_text(column), key=column)
        self._show_sort_arrow()
        self.query_one("#overview-cancel", Button).display = False
        self.query_one("#overview-progress", ProgressBar).display = False
        self._fill(self.message)
        table.focus()
        self.call_after_refresh(self._wrap_buttons)

    def on_screen_resume(self) -> None:
        """Back from another page: a profile made or deleted there counts on the way at once (Merkliste 220)."""
        for way in self.query(WayRow):
            way.show(workbench_way.COLLECTION)

    def visible(self) -> list:
        """The rows shown, in the chosen order: all, or without the folders that hold no game file; with text in
        the search only what it finds: by a platform's name, or by a game it holds."""
        from workbench_db import sort_rows

        hide = self.query_one("#overview-hide", Checkbox).value
        self.found, shown, self._for_games = workbench_search.shown_platforms(
            self.games, self.rows, self.pattern, self.filters)
        rows = [row for row in self.rows.values() if (row.has_games or row.sources or not hide or row.folder in self.kept)
                and not getattr(row, "merged_into", None)  # those are shown below the folder they go into
                and not getattr(row, "parent", None)  # collection subfolders: below their platform
                and row.folder in shown]
        return sort_rows(rows, self.sort_column, self.sort_descending)

    _SORTABLE = ("platform", "files", "games", "marked", "removed", "complete", "verified")
    _GROUPS = (("overview.delete", ("marked", "removed")), ("overview.metadata", ("complete",)),
               ("overview.nointro", ("verified",)))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        """A click on a column heading sorts by it; a second click turns the order round."""
        event.stop()
        if event.column_key.value in self._SORTABLE:
            self.sort_by(event.column_key.value)

    def sort_by(self, column: str) -> None:
        if column == self.sort_column:
            self.sort_descending = not self.sort_descending
        else:
            self.sort_column, self.sort_descending = column, False
        save_overview_sort(self.app.settings_path, self.sort_column, self.sort_descending)
        self._show_sort_arrow()
        self._fill()

    def _show_sort_arrow(self) -> None:
        """The two heading lines: Delete, Metadata and No-Intro in the middle above their columns, then the
        column names, those of numbers right-aligned like the numbers below them."""
        from workbench_db import column_text

        table = self.query_one("#overview-table", DataTable)
        ascii_only = getattr(self.app, "ascii", False)
        arrow = (" v" if self.sort_descending else " ^") if ascii_only else (" ▼" if self.sort_descending else " ▲")
        labels = {column: column_text(column) + (arrow if column == self.sort_column else "")
                  for column in self._COLUMNS}
        widths = self._column_widths(self.visible())
        line = "-" if ascii_only else "─"
        tops = {}
        for key, (first, *second) in self._GROUPS:
            # The table has no padding of its own (see compose): the line runs on across both columns.
            parts = _group_heading(tr(key), widths[first] + 2, widths[second[0]] + 2 if second else 0, line)
            tops.update(zip((first, *second), parts))
        for column, label in labels.items():
            column_object = table.columns[column]  # a ColumnKey equals its text
            width = widths[column] + 2
            name = f" {label} "
            if column in self._NUMBERS:  # right-aligned by hand, ending where the numbers end
                name = " " * (width - cell_len(label)) + label
            column_object.label = Text(tops.get(column, "") + "\n" + name)
            column_object.content_width = max(column_object.content_width, width)
        table.refresh()

    _COLUMNS = ("platform", "files", "games", "marked", "removed", "complete", "verified", "last_scan", "state",
                "golden")

    def _column_widths(self, rows) -> dict[str, int]:
        """Each column's widest text (heading, platforms, total) plus 2: the width of the line above the
        total. With the space on either side of every cell, a column is 2 wider still."""
        from workbench_db import column_text, name_labels
        from workbench_platforms import group_rows

        totals = overview_totals(rows, self._NUMBERS)
        texts = {"platform": [tr("overview.total"), tr("overview.found")]
                 + [self._INDENT * (2 if below else 1) + (label or self._platform_label(row))
                    for row in rows for below, label in name_labels(row, self.root_folder)]  # Merkliste 265
                 + [label for label, _rows in group_rows(rows)]}
        for index, column in enumerate((*self._NUMBERS, "last_scan", "state", "golden")):
            texts[column] = [self._row_texts(row)[index] for row in rows]
            if column in self._NUMBERS:
                texts[column].append(_number(column, totals[index]))
        return {column: max(cell_len(text) for text in [column_text(column), *values]) + 2
                for column, values in texts.items()}

    def _platform_label(self, row, below: bool = True) -> str:
        """A heading row: the platform's name in the golden copy (Merkliste 72). A row below it: the folder's
        name; the system it holds after an arrow where the name is another (SFC → snes); a star for own
        settings."""
        if getattr(row, "parent", None):
            from workbench_db import subfolder_label

            return subfolder_label(row)
        from workbench_db import platform_heading, shown_key

        if not below and row.folder in self.rows and not self.rows[row.folder].merged_into:
            return platform_heading(row)
        system = getattr(row, "golden_name", None) or getattr(row, "shown_system", None)
        return shown_key(row.folder) + (f"  → {system}" if system else "") + (" *" if row.has_own_config else "")

    def _own_label(self, row) -> str:
        from workbench_db import own_folder_label

        return own_folder_label(row, self.root_folder)

    def _platform_cell(self, row, below: bool = False, own: bool = False) -> Text:
        """The platform cell: a heading with the platform's name; below it its own folder (own) and the
        folders that go into it, one step further in, the system after the arrow in gray."""
        indent = self._INDENT + (self._INDENT if below else "")
        label = self._own_label(row) if own else self._platform_label(row, below)
        cell = _padded(indent + label + self._note(row, len(indent) + cell_len(label)))
        if getattr(row, "unassignable", False):  # its files fit no platform: grey, nothing to change (91)
            cell.stylize("italic #8a8a8a", 1 + len(indent), len(cell.plain))
            return cell
        if (getattr(row, "parent", None) and not getattr(row, "merged_into", None)) or row.state == "omitted":
            # a collection subfolder not integrated, a folder left out with n: yellow and italic (56, 73)
            yellow = "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"
            cell.stylize(f"italic {yellow}", 1 + len(indent), len(cell.plain))
            return cell
        if own or not below:
            arrow = label.rfind("  → ") if own else -1
            if arrow >= 0:
                cell.stylize("#888888", 1 + len(indent) + arrow, len(cell.plain))
            return cell
        system = getattr(row, "golden_name", None) or getattr(row, "shown_system", None)
        if system:
            from workbench_db import shown_key

            start = 1 + len(indent) + len(shown_key(row.folder))
            cell.stylize("#888888", start, start + len(f"  → {system}"))
        return cell

    def _note(self, row, used: int) -> str:
        """What a subfolder not integrated holds (Merkliste 266), as far as the terminal has room for it beside
        all columns; used: the columns its name takes."""
        from workbench_db import subfolder_note

        note = subfolder_note(row)
        if not note:
            return ""
        from workbench_db import subfolder_label

        widths = self._column_widths(self.visible())
        # The column is as wide as its longest name, which may be a subfolder's: they are not among visible().
        widths["platform"] = max([widths["platform"], *(cell_len(self._INDENT * 2 + subfolder_label(other))
                                                       for other in self.rows.values() if getattr(other, "parent", None))])
        spare = self.app.size.width - sum(width + 2 for width in widths.values()) - 4  # border and scroll bar
        room = widths["platform"] + max(spare, 0) - used
        text = _plain(self.app, f"  –  {note}")
        if cell_len(text) <= room:
            return text
        end = _plain(self.app, "…")
        return text[:room - len(end)].rstrip() + end if room >= 20 else ""

    _INDENT = "  "  # a platform sits one step in below its manufacturer
    MAKER = "*maker*"  # + the manufacturer's label: the key of a group's heading row

    def _grouped(self, visible) -> list:
        """By manufacturer; sorted by platform, within a manufacturer by the year the console came out."""
        from workbench_platforms import group_rows

        return group_rows(visible, by_year=self.sort_column == "platform", descending=self.sort_descending)

    def _sums(self, rows) -> list[Text]:
        green = "#55ff55" if getattr(self.app, "colors16", False) else "#3fb950"
        return [*(_padded(_number(name, value), justify="right", style=f"bold {green}")
                  for name, value in zip(self._NUMBERS, overview_totals(rows, self._NUMBERS))),
                _padded(""), _padded(""), _padded("")]

    def _fill(self, message: str | None = None) -> None:
        """Shows the visible rows and the total; the highlighted platform stays if it is still shown."""
        _show_filters(self, self.filters)
        table = self.query_one("#overview-table", DataTable)
        game = self.selected_game()
        selected, self.select_after = self.select_after or self.selected(), None
        self._show_sort_arrow()  # the line above the headings follows the widths of the rows
        before = [key.value for key in table.rows if key.value in self.rows]
        table.clear()
        visible = self.visible()
        self._shown_games = self.found.rows()
        if game is not None and selected is None:  # a found game stays, or else its platform (the search was cleared)
            selected = game.row if game.row in self._shown_games else game.platform
        green = "#55ff55" if getattr(self.app, "colors16", False) else "#3fb950"
        self._group_of = {}
        keys = []
        for label, rows in self._grouped(visible):
            table.add_row(_padded(label, style=f"bold {green}"), *self._sums(rows), key=self.MAKER + label)
            keys.append(self.MAKER + label)
            for row in rows:
                self._group_of[row.folder] = (label, self.MAKER + label)
                from workbench_db import OWN_ROW, own_folder_row, rows_below

                # Every platform a heading with its folders below, the own one first (Merkliste 72).
                table.add_row(self._platform_cell(row), *self._cells(row), key=row.folder)
                keys.append(row.folder)
                if row.folder in self._for_games:
                    keys += self._add_found(table, row.folder)  # it is here for its games: only these
                    continue
                self._group_of[OWN_ROW + row.folder] = (label, self.MAKER + label)
                table.add_row(self._platform_cell(row, below=True, own=True), *self._cells(own_folder_row(row)),
                              key=OWN_ROW + row.folder)  # with its own numbers (Merkliste 107)
                keys.append(OWN_ROW + row.folder)

                for below in rows_below(row, self.rows):  # folders that go into it, collection subfolders
                    self._group_of[below.folder] = (label, self.MAKER + label)
                    table.add_row(self._platform_cell(below, below=True), *self._cells(below), key=below.folder)
                    keys.append(below.folder)
                keys += self._add_found(table, row.folder)
        totals = self._totals()
        # A line above the total, as wide as each column's widest entry.
        widths = self._column_widths(visible)
        line = "-" if getattr(self.app, "ascii", False) else "─"
        table.add_row(*(_padded(line * widths[column], style="#888888") for column in self._COLUMNS), key=self.LINE)
        table.add_row(_padded(tr("overview.found" if self.found.total else "overview.total"), style="bold"),
                      *self._total_cells(),
                      _padded(""), _padded(""), _padded(""), key=self.TOTAL)
        if selected not in keys and workbench_search.is_game_row(selected or ""):  # found no more: its platform
            selected = selected.split("\n", 1)[0].removeprefix("*game*")
        if selected not in keys and selected in before:  # its row went: the next one still there, else the one before
            place = before.index(selected)
            selected = next((key for key in (*before[place:], *reversed(before[:place])) if key in keys), None)
        if selected in keys:
            table.move_cursor(row=keys.index(selected))
        elif len(keys) > 1:  # the first platform, not its manufacturer's heading
            table.move_cursor(row=1)
        self.query_one("#overview-status", Static).update(
            message or (workbench_search.status(self.found, len(visible),
                                                workbench_search.not_scanned(self.rows.values()))
                        if self.pattern.strip() or self.filters.of_games()
                        else tr("overview.status", platforms=len(visible), files=_count(totals[0]))))
        self._show_next_step()

    _TITLE_WIDTH = 60  # a longer title would push the numbers out of the terminal

    def _add_found(self, table, folder: str) -> list[str]:
        """The games the search found on a platform, below it; returns their rows' keys."""
        keys = []
        for game in self.found.games.get(folder, ()):
            style = _red(self.app) if game.discarded else ""
            values = {"files": _count(game.files), "marked": _count(game.marked)}
            table.add_row(_found_title(self, game.title, self._INDENT * 2, style),
                          *(_padded(values.get(column, ""), justify="right", style=style) for column in self._NUMBERS),
                          _padded(""), _padded(tr("game.marked") if game.discarded else "", style=style), _padded(""),
                          key=game.row)
            keys.append(game.row)
        if folder in self.found.more:
            keys.append(workbench_search.more_row(folder))
            table.add_row(_padded(self._INDENT * 2 + _plain(self.app, tr(
                "search.more", number=_count(self.found.more[folder]))), style="#888888"),
                *(_padded("") for _column in self._COLUMNS[1:]), key=keys[-1])
        return keys

    def selected_game(self):
        """The found game the cursor stands on; None on every other row."""
        return self._shown_games.get(_cursor_key(self.query_one("#overview-table", DataTable)))

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "overview-hide":
            event.stop()
            save_hide_empty(self.app.settings_path, event.value)
            self.kept.clear()
            self._fill()

    def action_toggle_hide_empty(self) -> None:
        box = self.query_one("#overview-hide", Checkbox)
        box.value = not box.value

    _NUMBERS = ("files", "games", "marked", "removed", "complete", "verified")

    @staticmethod
    def _row_texts(row, ascii_mode: bool = False) -> list[str]:
        from workbench_db import golden_text, state_text

        return [*(_number(name, getattr(row, name)) for name in OverviewScreen._NUMBERS),
                _when(row.last_scan), state_text(row) if not ascii_mode else state_text(row).replace("–", "-"),
                golden_text(row)]

    def _cells(self, row) -> list[Text]:
        # "changed" in yellow: the platform should be scanned again.
        yellow = "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"
        *numbers, when, state, golden = self._row_texts(row, getattr(self.app, "ascii", False))
        return [*(_padded(text, justify="right") for text in numbers), _padded(when),
                _padded(state, style=yellow if row.state == "changed" else ""),
                _padded(golden, style=yellow if getattr(row, "golden", None) == "outdated" else "")]

    def _totals(self) -> list:
        return overview_totals(self.visible(), self._NUMBERS)

    def _total_cells(self) -> list[Text]:
        """The sum of the platforms, or while searching what was found (Merkliste 273)."""
        totals = workbench_search.found_totals(self.found, self._NUMBERS) or self._totals()
        return [_padded("" if value is None else _number(name, value), justify="right", style="bold")
                for name, value in zip(self._NUMBERS, totals)]

    def dismiss(self, result=None):
        """Closing keeps the rows as shown, with what scanning here changed: the way back starts from them."""
        self.app._overview_rows = (self.root_folder, list(self.rows.values()))
        return super().dismiss(result)

    def set_row(self, row) -> None:
        """A platform's new numbers, for example as soon as scan all has finished it."""
        if row.folder not in self.rows:
            return
        self.rows[row.folder] = row
        self.games.forget()
        table = self.query_one("#overview-table", DataTable)
        self._show_sort_arrow()  # the line above the headings follows the widths (before the cells redraw)
        columns = (*self._NUMBERS, "last_scan", "state", "golden")
        if row.folder in {key.value for key in table.rows}:
            for column, cell in zip(columns, self._cells(row)):
                table.update_cell(row.folder, column, cell)
            table.update_cell(row.folder, "platform", self._platform_cell(row))
            from workbench_db import OWN_ROW, own_folder_row

            if OWN_ROW + row.folder in {key.value for key in table.rows}:  # a new name shows behind the arrow too
                table.update_cell(OWN_ROW + row.folder, "platform", self._platform_cell(row, below=True, own=True))
                for column, cell in zip(columns, self._cells(own_folder_row(row))):  # Merkliste 107
                    table.update_cell(OWN_ROW + row.folder, column, cell)
            group = getattr(self, "_group_of", {}).get(row.folder)
            if group is not None:
                label, key = group
                members = [self.rows[folder] for folder, (other, _key) in self._group_of.items()
                           if other == label and folder in self.rows]  # not the own folder's row
                for column, cell in zip(columns, self._sums(members)):
                    table.update_cell(key, column, cell)
        for column, cell in zip(self._NUMBERS, self._total_cells()):
            table.update_cell(self.TOTAL, column, cell)
        self._show_next_step()

    def selected(self) -> str | None:
        table = self.query_one("#overview-table", DataTable)
        if not table.row_count:
            return None
        from workbench_db import own_row_folder

        key = own_row_folder(table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value)
        return key if key in self.rows else None

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_open()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        actions = {"overview-open": self.action_open, "overview-scan": self.action_scan_menu,
                   "overview-cancel": self.app.cancel_scan_all,
                   "overview-more": self.action_more, "overview-next": self.action_next}
        actions[event.button.id]()

    def _show_next_step(self) -> None:
        """The colored button: scan what is not up to date, else sync with the golden copy, else export."""
        step, number = workbench_way.next_step(self.rows.values(), self.app.way_facts())
        button = self.query_one("#overview-next", Button)
        button.label = Text({
            workbench_way.COLLECTION: _plain(self.app, workbench_way.counted("way.scan", number)),
            workbench_way.GOLDEN: _with_key(tr("keys.short.cleanup_all"), "F12"),
            workbench_way.DEVICES: _plain(self.app, tr("profile.export"))}[step])
        for station in workbench_way.STATIONS:
            button.set_class(station == step, f"next-{station}")
        for way in self.query(WayRow):
            way.show(workbench_way.COLLECTION)
        self.call_after_refresh(self._wrap_buttons)

    def action_next(self) -> None:
        step, _number = workbench_way.next_step(self.rows.values(), self.app.way_facts())
        if step == workbench_way.COLLECTION:
            if not self._waiting():
                self.app.scan_all(self, False, outdated=True)
        elif step == workbench_way.DEVICES:  # the page with the devices, where the export starts
            self.app.go_station(workbench_way.DEVICES)
        else:
            self.action_cleanup_all()

    def action_more(self) -> None:
        if self._waiting():
            return
        from workbench_db import name_tip

        row = self.rows.get(self.selected())
        entries = [(tr("overview.merge"), "j", self.action_merge),
                   (tr("overview.rename"), "F2", self.action_rename,
                    getattr(row, "can_be_named", False), name_tip(row)),
                   (tr("overview.sources"), "", self.action_sources),
                   (tr("dat.menu"), "", self.action_lists),
                   (tr("dat.check_menu"), "", lambda: self.action_lists(True)),
                   (tr("keys.short.cleanup_all"), "F12", self.action_cleanup_all),
                   (tr("window.button.folder"), "f", self.action_folder)]
        if self.app.config_file is not None:
            entries.append((tr("window.button.settings"), "s", self.action_settings))
        self.app.menu([*entries, (tr("keys.short.all"), "F1", self.app.action_show_keys)])

    def action_scan_menu(self, full: bool = False) -> None:
        """Scan: the highlighted platform, all, or only what is outdated (Merkliste 141); Deep Scan (d, or the
        button in the question of Scan, 167) asks the same."""
        if self._waiting():
            return

        def chosen(what) -> None:
            if what == "one":
                self.action_scan(full)
            elif what == "deep":
                self.action_scan_menu(True)
            elif what is not None:
                self.app.scan_all(self, full, **({"outdated": True} if what == "outdated" else {}))

        platform = self.selected()
        buttons = [("overview.scan_one", "one")] if platform is not None else []
        self.app.ask("question", tr("overview.full" if full else "overview.scan"),
                     tr("overview.scan_question", platform=platform or "–"),
                     [*buttons, ("overview.scan_all", "all"), ("overview.scan_outdated", "outdated"),
                      *([] if full else [("overview.full", "deep")]), ("settings.cancel", None)], "one", chosen)

    def action_open(self, rescan: bool = False) -> None:
        if self.filter_focused():  # Enter in the filter: to the table
            self.action_leave_filter()
            return
        platform, game = self.selected(), self.selected_game()
        key = _cursor_key(self.query_one("#overview-table", DataTable)) or ""
        if game is not None:
            platform = game.platform
        elif workbench_search.is_more_row(key):
            platform = workbench_search.more_platform(key)
        if platform is None or self._waiting():
            return
        if game is not None:
            self.app.opened_at = self.app.go_to = game
            self.dismiss((platform, False, False))
            return
        if getattr(self.rows[platform], "unassignable", False):  # Merkliste 91
            from workbench_distribute import list_file

            self.show_status(tr("overview.unassignable_locked", folder=platform,
                                file=list_file(self.app.collection_root)))
            return
        if self.rows[platform].state in ("no_games", "omitted"):  # never scanned, never opened
            self.show_status(tr("overview.no_games_locked", platform=platform))
            return
        row = self.rows[platform]
        if row.parent and not row.merged_into and not rescan:  # not integrated: what it holds (Merkliste 55)
            from workbench_db import subfolder_contents

            try:
                text = subfolder_contents(self.app.collection_root, platform)
            except OSError as error:
                self.app.show_message("error", tr("subfolder.contents_title"), str(error))
                return
            self.app.show_message("info", tr("subfolder.contents_title"), text)
            return
        if row.parent:  # an integrated collection subfolder: its platform opens, with it
            platform = row.merged_into or row.parent
        self.dismiss((platform, rescan, False))

    def _subfolder(self, platform) -> bool:
        """Only j works on a collection subfolder; the other keys of a platform say so."""
        if getattr(self.rows.get(platform), "parent", None):
            self.show_status(tr("subfolder.only_j", folder=platform))
            return True
        return False

    def action_golden_view(self, devices: bool = False) -> None:
        """g: the golden copy, one row per folder, as the window shows it; Enter shows a folder's files."""
        from workbench_golden import golden_folder, golden_overview

        if self._waiting():
            return
        states = {folder: row.golden for folder, row in self.rows.items() if getattr(row, "golden", None)}
        rows = golden_overview(self.root_folder, states)
        self.app._golden_pattern = ""  # the page opens with everything it has
        self.app.filters["golden"].clear()
        self.app._devices_pattern = ""
        self.app.push_screen((DevicesScreen if devices else GoldenOverviewScreen)(
            self.root_folder, rows, golden_folder(self.root_folder)))

    def action_toggle_no_games(self) -> None:
        """n: the highlighted folder holds no games (or does again)."""
        from workbench_db import toggle_no_games

        platform = self.selected()
        if platform is None or self._waiting() or self._subfolder(platform):
            return
        row = toggle_no_games(self.root_folder, platform, self.app.config_loader())
        # Where Hide empty is on it stays in sight until the page opens anew, so that n can be pressed again.
        self.kept.add(platform)
        note = (tr("overview.no_games_hidden", platform=platform)
                if row.state in ("no_games", "omitted") and self.query_one("#overview-hide", Checkbox).value else None)
        if row.state not in ("no_games", "omitted") or self.rows[platform].merged_into or any(
                other.merged_into == platform for other in self.rows.values()):
            # A merge changed with it, or it may join one again (sms into mastersystem): the rows anew.
            self.dismiss(("reload", platform, note, self.kept))
            return
        self.rows[platform] = row
        self._fill(note)
        self.query_one(WayRow).show(workbench_way.COLLECTION)  # the way counts it no more (Merkliste 231)

    def action_scan(self, full: bool = False) -> None:
        """r, F5 and Scan, One: the highlighted platform is scanned here, in the overview; Enter opens it."""
        platform = self.selected()
        if platform is None or self._waiting():
            return
        if self.rows[platform].state in ("no_games", "omitted"):
            self.show_status(tr("overview.no_games_locked", platform=platform))
            return
        if self.rows[platform].parent:  # a collection subfolder: its platform, with it if integrated
            platform = self.rows[platform].merged_into or self.rows[platform].parent
        self.app.scan_all(self, full, only=platform)

    def action_scan_all(self) -> None:
        if not self._waiting():
            self.app.scan_all(self, False)

    async def action_escape(self) -> None:
        """Esc and q: a merge being chosen is cancelled first; otherwise the program ends."""
        if self.merge_source is not None:
            self.merge_source = None
            self.show_status(tr("merge.cancelled"))
            return
        if self.pattern:  # first all platforms again
            self.action_leave_filter(clear=True)
            return
        if self.clear_filters():
            return
        await self.run_action("app.quit")

    def action_lists(self, check: bool = False) -> None:
        """No-Intro's lists over the overview (P1); check: asks at once whether to check the files."""
        from workbench_dat import platform_counts

        if not self._waiting():
            self.app.push_screen(DatScreen(self.root_folder, platform_counts(self.root_folder), check))

    def action_sources(self) -> None:
        """Collections...: include another roms folder, only in the database, or take one out (Merkliste 50)."""
        if not self._waiting():
            self.dismiss("sources")

    def action_settings(self) -> None:
        """s: the general settings, for all platforms (Merkliste 102); the overview comes back afterwards."""
        if not self._waiting():
            self.dismiss(("settings", self.selected()))

    def action_merge(self) -> None:
        """j or Merge...: first on the platform to merge, then on the target."""
        platform = self.selected()
        if platform is None or self._waiting():
            return
        if getattr(self.rows.get(platform), "unassignable", False):
            from workbench_distribute import list_file

            self.show_status(tr("overview.unassignable_locked", folder=platform,
                                file=list_file(self.app.collection_root)))
            return  # Merkliste 91: nothing to change
        if self.merge_source is None and getattr(self.rows.get(platform), "parent", None):
            self.app.integrate(self, platform)  # a collection subfolder: into its platform, or left out again
            return
        if self.merge_source is None:
            if getattr(self.rows.get(platform), "merged_into", None):
                self.app.unmerge_platform(self, platform)
                return
            row = self.rows.get(platform)
            if row is not None and row.system is None and not row.golden_name:
                self.app.distribute(self, platform)  # a mixed folder is spread (Merkliste 68), another merged
                return
            self.merge_source = platform
            self.show_status(tr("merge.choose_target", source=platform))
            return
        source, self.merge_source = self.merge_source, None
        self.app.merge_platforms(self, source, platform)

    def action_rename(self) -> None:
        """F2 or More: the name of a folder without a known system in the golden copy."""
        platform = self.selected()
        if platform is None or self._waiting() or self._subfolder(platform):
            return
        self.merge_source = None
        self.app.rename_platform(self, platform)

    def action_normalize(self) -> None:
        """v: plans that the folders of one system go into one."""
        if not self._waiting():
            self.merge_source = None
            self.app.normalize(self)

    def action_system(self) -> None:
        """t: which system the highlighted platform holds, by hand."""
        platform = self.selected()
        if platform is None or self._waiting() or self._subfolder(platform):
            return
        self.merge_source = None
        self.app.assign_system(self, platform)

    def action_cleanup_all(self) -> None:
        """F12: the golden copy of every scanned platform, after one question."""
        if not self._waiting():
            self.app.build_golden(self)

    def action_folder(self) -> None:
        if not self._waiting():
            self.dismiss("folder")

    def _waiting(self) -> bool:
        """While something runs in the background the overview's keys wait: a note says so, instead of
        the key doing nothing without a word."""
        if self.scanning:
            self.app.notify(tr("overview.wait"), timeout=4)
        return self.scanning

    def set_scanning(self, scanning: bool) -> None:
        self.scanning = scanning
        if not scanning:
            self.query_one("#overview-progress", ProgressBar).display = False
        for widget_id in ("#overview-open", "#overview-scan", "#overview-more", "#overview-next"):
            self.query_one(widget_id).disabled = scanning
        self.query_one("#overview-cancel", Button).display = scanning
        self.call_after_refresh(self._wrap_buttons)

    def on_resize(self, event) -> None:
        self.call_after_refresh(self._wrap_buttons)

    _GUTTER = 2  # columns between two buttons, as grid-gutter in the CSS

    @classmethod
    def button_columns(cls, widths: list[int], available: int) -> int:
        """The most columns whose widest cells, with the gaps between them, fit into available."""
        for columns in range(len(widths), 1, -1):
            if sum(max(widths[i::columns]) for i in range(columns)) + cls._GUTTER * (columns - 1) <= available:
                return columns
        return 1

    def _wrap_buttons(self) -> None:
        """Buttons and switches in as many columns as the terminal is wide; the rest on further lines."""
        self.wrap(self.query("#overview-buttons"))

    @classmethod
    def wrap(cls, rows) -> None:
        if not rows:  # called late, while the page is being rebuilt or closed
            return
        row = rows.first()
        shown = [widget for widget in row.children if widget.display]
        if not shown or not row.size.width:
            return
        columns = cls.button_columns([widget.outer_size.width for widget in shown], row.size.width)
        lines = -(-len(shown) // columns)
        if row.styles.grid_size_columns != columns or row.styles.height is None or row.styles.height.value != lines:
            row.styles.grid_size_columns = columns
            row.styles.height = lines

    def show_progress(self, text: str, done: float, total: int) -> None:
        """Scan, merge, enrich and F12 for all platforms: the step in the status line, the bar below it."""
        self.show_status(text)
        bar = self.query_one("#overview-progress", ProgressBar)
        bar.display = True
        bar.update(total=max(total, 1), progress=done)

    def show_status(self, text: str) -> None:
        self.query_one("#overview-status", Static).update(text)


def _count(value) -> str:
    return "–" if value is None else f"{value:,}".replace(",", ".")


def _group_heading(name: str, first: int, second: int, line: str) -> tuple[str, str]:
    """The first heading line above two adjacent columns of the given widths (with their spaces): a line
    with the name in its middle, split into the two columns' parts. A space at either end keeps it apart
    from the neighbouring columns. A wide character (Japanese) never falls on the border."""
    label = f" {name} "
    inner = first + second - 2
    before = max(0, (inner - cell_len(label)) // 2)
    after = max(0, inner - before - cell_len(label))
    cells = [" ", *([line] * before), *label, *([line] * after), " "]
    left, width = [], 0
    while cells and width + cell_len(cells[0]) <= first:
        width += cell_len(cells[0])
        left.append(cells.pop(0))
    return "".join(left) + " " * (first - width), "".join(cells)


def _padded(text: str, **options) -> Text:
    """A cell of the overview with a space on either side (the table has no padding of its own).
    Right-aligned it ends at the column's edge: Rich drops a trailing space there anyway."""
    if options.get("justify") == "right":
        return Text(f" {text}", **options)
    return Text(f" {text} ", **options)


def _percent(value) -> str:
    return "–" if value is None else f"{value} %"


def _number(column: str, value) -> str:
    """A cell of the overview: Metadata complete and the verified games in percent, the others as a count."""
    return _percent(value) if column in ("complete", "verified") else _count(value)


def overview_totals(rows, columns) -> list:
    from workbench_db import overview_totals as totals

    return totals(rows, columns)


def _is_collection(folder: Path) -> bool:
    """A roms folder or a game repository: opens its overview (or the question for a repository)."""
    from workbench_db import is_collection, is_repository

    return is_collection(folder) or is_repository(folder)


def _when(moment: str | None) -> str:
    return moment.replace("T", " ")[:16] if moment else tr("overview.never")


class RegionList(OptionList):
    """The region priority, best first. Shift+Up/Down move the highlighted region, Delete removes it."""

    BINDINGS = [
        Binding("shift+up", "screen.move_region(-1)", show=False),
        Binding("shift+down", "screen.move_region(1)", show=False),
        Binding("delete", "screen.remove_region", show=False),
    ]


class KeysScreen(Page):
    """All keys of the current view, grouped, in place of the list or the overview (F1 or ?)."""

    BINDINGS = [Binding("escape,f1,question_mark", "close", show=False)]

    def __init__(self, context: str, collection: bool):
        super().__init__()
        self.context = context
        self.collection = collection

    def compose(self) -> ComposeResult:
        from workbench_keys import key_notes, key_sections, keys_title

        ascii = getattr(self.app, "ascii", False)
        green = _green(self.app)
        title = keys_title(self.context)
        with Horizontal(id="keys-head"):
            yield Static(Text(title.replace("–", "-") if ascii else title, style=f"bold {green}"), id="keys-title")
            yield Static(tr("keys.close_hint"), id="keys-hint", markup=False)
        sections = key_sections(self.context, window=False, collection=self.collection, ascii=ascii)
        left = (len(sections) + 1) // 2
        columns = [self._column(part, green) for part in (sections[:left], sections[left:]) if part]  # one section: one column
        # Side by side only if both fit (each with its padding); a narrow terminal shows them one below the other.
        widths = [max(cell_len(line) for line in text.plain.split("\n")) for text in columns]
        side_by_side = sum(widths) + 7 * len(widths) <= self.app.size.width
        with VerticalScroll(id="keys-body"):
            with (Horizontal if side_by_side else Vertical)(id="keys-columns"):
                for text in columns:
                    yield Static(text, classes="keys-column")
            notes = key_notes(self.context)
            if notes:
                yield Static(Text(tr("keys.section.notes").upper(), style="bold"), id="keys-notes-title")
                bullet = "-" if getattr(self.app, "ascii", False) else "•"
                with Vertical(id="keys-notes"):
                    for note in notes:  # one point each, wrapped under its own text
                        with Horizontal(classes="keys-note"):
                            yield Static(Text(bullet, style=green), classes="keys-bullet")
                            yield Static(note, classes="keys-note-text", markup=False)

    @staticmethod
    def _column(sections, green: str) -> Text:
        width = max(cell_len(key) for _title, rows in sections for key, _text in rows)
        text = Text()
        for index, (title, rows) in enumerate(sections):
            if index:
                text.append("\n")
            text.append(title.upper() + "\n", style="bold")
            for key, description in rows:
                text.append("  ")
                text.append(key + " " * (width - cell_len(key) + 3), style=f"bold {green}")
                text.append(description + "\n")
        text.rstrip()
        return text

    def action_close(self) -> None:
        self.dismiss(None)


class InfoScreen(Page):
    """The game view (Enter) or the gamelist report (More) in place of the list: blocks of workbench_view."""

    BINDINGS = [Binding("escape,q,Q", "close", show=False), Binding("enter", "close_kind('game')", show=False),
                Binding("g,G", "to_golden", show=False), Binding("e,E", "edit", show=False),
                Binding("pageup", "page(-1)", show=False, priority=True),
                Binding("pagedown", "page(1)", show=False, priority=True),
                Binding("s,S", "search", show=False), Binding("o,O", "open_folder", show=False),
                Binding("p,P", "in_list", show=False), Binding("f1,question_mark", "show_keys", show=False)]

    def __init__(self, kind: str, title: str, subtitle: str, blocks: list, found: bool = False):
        super().__init__()
        self.found = found  # opened from the search: Esc leads back there, p to the list (Merkliste 253)
        self.kind = kind
        self.title_text = title
        self.subtitle = subtitle
        self.blocks = blocks

    def station(self) -> str:
        """The station of the way this page belongs to."""
        return workbench_way.COLLECTION

    def compose(self) -> ComposeResult:
        yield from page_top(self.app, self.station())
        with Horizontal(id="keys-head"):
            yield Static(self._head(), id="keys-title")
            yield Static(self._plain(tr("report.close_hint" if self.kind == "report"
                                           else "game.view.tui_hint")), id="keys-hint", markup=False)
        with VerticalScroll(id="info-body"):
            yield Static(self.text(self.accent()), id="info-text")
        if self.found:
            button = Button(tr("game.view.in_list"), id="game-list", compact=True)
            button.can_focus = False  # Enter goes back, also after a click on it
            yield button

    def _head(self) -> Text:
        head = Text(self._plain(self.title_text), style=f"bold {self.accent()}")
        if self.subtitle:
            head.append("   " + self._plain(self.subtitle), style="#888888")
        return head

    def show(self, title: str, subtitle: str, blocks: list) -> None:
        """Another game, or the same one with more known about it (Merkliste 165)."""
        other = (title, subtitle) != (self.title_text, self.subtitle)
        self.title_text, self.subtitle, self.blocks = title, subtitle, blocks
        if not self.is_attached:
            return
        self.query_one("#keys-title", Static).update(self._head())
        self.query_one("#info-text", Static).update(self.text(self.accent()))
        if other:
            self.query_one("#info-body", VerticalScroll).scroll_home(animate=False)

    def action_page(self, step: int) -> None:
        """Page Up and Page Down: the previous or next game of the list; the report scrolls by a page."""
        if self.kind == "report":
            body = self.query_one("#info-body", VerticalScroll)
            (body.scroll_page_down if step > 0 else body.scroll_page_up)(animate=False)
        elif not self.page(step):
            self.app.notify(tr("game.view.no_more"), timeout=3)

    def page(self, step: int) -> bool:
        return self.app.page_game(self, step)

    def action_search(self) -> None:
        """s: the game at ScreenScraper, by its name."""
        if self.kind == "game":
            self.app.search_listed(self)

    def action_open_folder(self) -> None:
        if self.kind == "game":
            self.app.open_game_folder()

    def accent(self) -> str:
        """The colour of the title and the headings: green; the golden copy's view in yellow."""
        if self.kind == "golden_game":
            return "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"
        return _green(self.app)

    def _plain(self, text: str) -> str:
        if getattr(self.app, "ascii", False):
            for sign, plain in (("◀", "<"), ("★", "*"), ("–", "-"), ("✎", "(e)"), ("⇐", "<="), ("·", "-"),
                                ("✓", "v"), ("↑", " Up"), ("↓", " Down")):
                text = text.replace(sign, plain)
        return text

    def text(self, green: str = "") -> Text:
        text = Text()
        for index, block in enumerate(self.blocks):
            if block[0] == "heading":
                text.append(("" if index == 0 else "\n") + self._plain(block[1]).upper() + "\n",
                            style=f"bold {green}".strip())
            elif block[0] == "field":
                text.append("  " + self._plain(block[1]) + ": ", style="bold")
                text.append(self._plain(("✓ " if block[3:] == ("verified",) else "") + block[2]) + "\n")
            elif block[0] == "note":
                text.append("  " + self._plain(block[1]) + "\n", style="#888888")
            else:
                text.append("  " + self._plain(block[1]) + "\n")
        text.rstrip()
        return text

    def action_close(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "game-list":
            event.stop()
            self.action_in_list()

    def action_in_list(self) -> None:
        """p in the view of a game the search found: its platform's list at this game."""
        if self.found:
            self.dismiss("list")

    def action_close_kind(self, kind: str) -> None:
        if kind == self.kind:
            self.dismiss(None)

    def action_to_golden(self) -> None:
        """g: the golden copy, as from the list below (the app's own keys rest while this page is open)."""
        self.app.action_to_golden()

    def action_show_keys(self) -> None:
        """F1 and ?: the keys of the game view; F1, ? or Esc close them again."""
        self.app.push_screen(KeysScreen("game", True))

    def action_edit(self) -> None:
        """e: the form for the game's information (the app opens it once this view is closed)."""
        if self.kind == "game":
            self.dismiss("edit")


LOCKED_STYLE = "italic #b0b0b0"  # a game of the golden copy locked by hand (Merkliste 29): light grey


class GoldenGamesTable(Table):
    """The games of a folder of the golden copy: Shift with an arrow chooses several."""

    BINDINGS = [Binding("shift+up", "screen.extend(-1)", show=False), Binding("shift+down", "screen.extend(1)", show=False),
                Binding("ctrl+a", "screen.choose_all", show=False)]


class GoldenScreen(PlatformFilter, Page):
    """Enter on a folder of the golden copy: its folder's fields above, its games below in columns (name, media,
    description, size, rating, players, year); a click on a heading sorts by it, a second one the other way round.
    Enter shows a game; x locks the games chosen (no export takes them), k frees them, t chooses another version of
    a game; g, q or Esc go back to the folders, o opens the folder. Search and filters as on the other pages; the
    pictures are in the window only."""

    FILTER_STORE, FILTER_TABLE = "_games_pattern", "#golden-games"
    FILTER_HINT = "way.search_games"
    PLACE = "games"
    MARK = "* "  # in front of the games chosen together

    BINDINGS = [Binding("t,T", "other_version", show=False), Binding("l,L", "app.open_filters", show=False),
                Binding("f12", "sync", show=False), Binding("b,B", "export", show=False),
                Binding("escape,q,Q,g,G", "close", show=False), Binding("o,O", "open_folder", show=False),
                Binding("enter", "open", show=False, priority=True),
                Binding("x,X", "lock", show=False), Binding("k,K", "unlock", show=False),
                Binding("e,E", "edit", show=False), Binding("f2", "rename_file", show=False),
                Binding("number_sign", "number", show=False), Binding("r,R", "as_rules", show=False),
                Binding("f1,question_mark", "show_keys", show=False)]
    COLUMNS = ("name", "media", "desc", "size", "rating", "players", "year")
    _FIRST_DOWN = ("media", "desc", "size", "rating", "players")  # the most or best first; name and year ascending
    FOLDER = "*folder*"  # + the folder's name: its heading row, if a platform has several

    def __init__(self, page, golden, root=None):
        super().__init__()
        self.root_folder = root  # the roms folder: x and k store the locks in its database
        self.changed = False  # a game was locked or freed: the profile's figures are counted again
        self.page = page
        self.device = page.device  # the games of a device, of all platforms
        if self.device:
            self.PLACE, self.FILTER_HINT = "device", "way.search_device"
            self.COLUMNS = ("name", "year", "rating", "size", "on_device")
        self.platform = page.platform  # whose versions are read
        self.folder = page.folder
        self.golden = golden
        self.versions = None  # the platform's files in the collection, once a game's view asked for them
        self.start_at = None  # the game of the search the list opens at
        self.from_hit = False  # its view lies on top: Esc there leads straight back to the search (Merkliste 253)
        self.games = {f"{game.folder}/{game.file}": game for game in page.games}
        self._marks_shown = not self.device and any(game.verified is not None for game in page.games)
        self.sort_column, self.sort_descending = "name", False
        self.order: list = []
        self.chosen: list = []  # several games chosen together, in the order shown; else the cursor counts
        self._anchor = self._extended_to = None  # where that choice began and ended
        self._unknown = 0  # so many games no filter could judge
        self._several = False  # the platform has several folders

    def _yellow(self) -> str:
        """The color of its station."""
        if self.device:
            return self._blue()
        return "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"

    def station(self) -> str:
        return workbench_way.DEVICES if self.device else workbench_way.GOLDEN

    def compose(self) -> ComposeResult:
        head = Text(f"{workbench_way.title(workbench_way.DEVICES)} {_plain(self.app, '›')} {self.page.title}" if self.device
                    else self.page.title, style=f"bold {self._yellow()}")
        if self.page.subtitle:
            head.append("   " + self.page.subtitle, style="#888888")
        yield from page_top(self.app, self.station())
        yield from self.filter_row()
        with Horizontal(id="keys-head"):
            yield Static(head, id="keys-title")
            yield Static("", id="keys-hint", markup=False)
        if self.device:
            yield Static(Text(self._going(), style=self._yellow()), id="golden-games-summary")
        else:
            yield Static(Text(self.summary_text(), style=self._yellow()), id="golden-games-summary")
        yield GoldenGamesTable(id="golden-games", cursor_type="row", zebra_stripes=False)
        yield Static(self._hint(), id="golden-games-hint", markup=False)

    def _hint(self) -> str:
        """The keys below the games; the pictures (z) are in the window only."""
        parts = tr("golden.games.hint" if self.page.selection is None else "golden.games.hint_profile").split(" · ")
        return _plain(self.app, " · ".join(part for part in parts if not part.startswith("z ")))

    def refill(self) -> None:
        self.fill()

    def _show_count(self, unknown: int) -> None:
        everything = len(self.games)
        if self.device and not self.filters.platform:  # those of the platforms it takes
            everything = max(sum(game.reason != "platform" for game in self.games.values()), len(self.order))
        text = workbench_filter.shown_count(len(self.order), everything)
        if self.chosen:
            text += " · " + tr("golden.games.chosen", count=len(self.chosen))
        self.query_one("#keys-hint", Static).update(_plain(self.app, workbench_filter.with_unknown(text, unknown)))

    def on_mount(self) -> None:
        self.fill()
        table = self.query_one("#golden-games", DataTable)
        table.focus()
        if self.start_at in self.games:
            table.move_cursor(row=table.get_row_index(self.start_at))
            self.from_hit = True
            self.call_after_refresh(self.action_open)
        _show_filters(self, self.filters)

    def summary_text(self) -> str:
        """The fields of each folder on a line of its own: "Ordner nes   Spieldateien: 2 · Größe: 3 KB ..."."""
        lines: list[str] = []
        for block in self.page.blocks:
            if block[0] == "heading":
                lines.append(block[1])
            elif block[0] == "field" and block[1] != tr("golden.view.folder"):  # the path stands in the title
                lines[-1] += ("   " if " · " not in lines[-1] and ":" not in lines[-1] else " · ") + \
                    f"{block[1]}: {self._state(block[2]) if block[1] == tr('golden.view.state') else block[2]}"
            elif block[0] == "note":
                lines.append(block[1])
        text = "\n".join(lines)
        return text.replace("·", "-").replace("–", "-") if getattr(self.app, "ascii", False) else text

    def _state(self, read: str) -> str:
        """Another version chosen here makes the folder outdated."""
        page = next((screen for screen in self.app.screen_stack if isinstance(screen, StationPage)), None)
        rows = page.rows.values() if page is not None else ()
        return next((tr(f"overview.golden.{row.state}") for row in rows
                     if row.platform == self.page.platform and row.state), read)

    @staticmethod
    def _title(column: str) -> str:
        if column in ("media", "desc"):
            return tr(f"golden.column.{column}")
        if column == "on_device":
            return tr("devices.column.on_device")
        return tr("window.column.title" if column == "name" else f"window.column.{column}")

    def _going(self) -> str:
        """How much goes to the device."""
        from workbench_devices import going_text

        return _plain(self.app, " · ".join(going_text(self.page)))

    def fill(self) -> None:
        """The games in the order chosen; those of a platform with several folders below their folder."""
        from workbench_devices import game_text, goes_along
        from workbench_games_page import neighbour, visible_games
        from workbench_golden import sort_games
        from workbench_state import format_kb

        table = self.query_one("#golden-games", DataTable)
        if self.device:
            self.query_one("#golden-games-summary", Static).update(Text(self._going(), style=self._yellow()))
        focus, before = _cursor_key(table), self.order
        _show_filters(self, self.filters)
        table.clear(columns=True)
        ascii_only = getattr(self.app, "ascii", False)
        arrow = (" v" if self.sort_descending else " ^") if ascii_only else (" ▼" if self.sort_descending else " ▲")
        right = ("media", "size", "rating", "year")
        for column in self.COLUMNS:
            label = self._title(column) + (arrow if column == self.sort_column else "")
            table.add_column(Text(label, justify="right" if column in right else
                                  "center" if column == "desc" else "left"), key=column)
        shown, self._unknown = visible_games(self.games.values(), self.pattern, self.filters, self.device)
        games = sort_games(shown, self.sort_column, self.sort_descending)
        folders = sorted({game.folder for game in games}, key=str.casefold)
        several = self._several = len(folders) > 1
        self.order = []
        there = {game.path for game in games}
        self.chosen = [key for key in self.chosen if key in there]
        marked = set(self.chosen)
        for folder in folders if several else [None]:
            if several:
                table.add_row(_padded(folder, style=f"bold {self._yellow()}"),
                              *(_padded("") for _ in self.COLUMNS[1:]), key=self.FOLDER + folder)
            for game in games:
                if several and game.folder != folder:
                    continue
                style = LOCKED_STYLE if game.locked else "#888888" if game.reason else \
                    self._blue() if game.leaving else ""
                if self.device and goes_along(game):
                    style = self._blue() if game.on_device else ""
                facts = game.facts(ascii_only)
                cells = {"name": self._game_name(game, game.path in marked),
                         "media": str(game.media_count) if game.media_count else "-",
                         "desc": ("+" if ascii_only else "✓") if game.described else "",
                         "size": format_kb(game.size), "on_device": game_text(game) if self.device else "", **facts}
                key = f"{game.folder}/{game.file}"
                table.add_row(*(_padded(cells[column], style=style, justify="right" if column in right else
                                        "center" if column == "desc" else "left") for column in self.COLUMNS),
                              key=key)
                self.order.append(key)
        target = focus if focus in there else neighbour(self.order, before, focus)
        if target is not None:
            table.move_cursor(row=table.get_row_index(target))
        self._show_count(self._unknown)

    def _blue(self) -> str:
        """Another version of the game comes at the next F12."""
        return "#55ffff" if getattr(self.app, "colors16", False) else "#58a6ff"

    def _game_name(self, game, marked: bool) -> str:
        from workbench_devices import goes_along

        if self.device:
            goes = ("+ " if getattr(self.app, "ascii", False) else "✓ ") if goes_along(game) else "  "
        elif self._marks_shown:  # as in a platform's list
            goes = ("v " if getattr(self.app, "ascii", False) else "✓ ") if game.verified else "  "
        else:
            goes = ""
        return ("  " if self._several else "") + (self.MARK if marked else "") + goes + game.name

    # Several games chosen together ------------------------------------------------------------------

    def _choose(self, keys: list) -> None:
        table, before = self.query_one("#golden-games", DataTable), set(self.chosen)
        self.chosen = keys if len(keys) > 1 else []
        marked = set(self.chosen)
        for key in before ^ marked:
            if key in self.games:
                game = self.games[key]
                style = table.get_cell(key, "name").style
                table.update_cell(key, "name", _padded(self._game_name(game, key in marked), style=style),
                                  update_width=True)
        self._show_count(self._unknown)

    def action_extend(self, step: int) -> None:
        table = self.query_one("#golden-games", DataTable)
        at = _cursor_key(table)
        if at not in self.order:
            return
        if not self.chosen:
            self._anchor = at
        to = max(0, min(len(self.order) - 1, self.order.index(at) + step))
        self._extended_to = self.order[to]
        table.move_cursor(row=table.get_row_index(self._extended_to))
        first, last = sorted((self.order.index(self._anchor), to))
        self._choose(self.order[first:last + 1])

    def action_choose_all(self) -> None:
        self._extended_to = _cursor_key(self.query_one("#golden-games", DataTable))
        self._anchor = self.order[0] if self.order else None
        self._choose(list(self.order))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """An arrow without Shift, or a click: that game alone."""
        if self.chosen and event.row_key.value != self._extended_to \
                and _cursor_key(event.data_table) == event.row_key.value:
            self._choose([])

    def selected_games(self) -> list:
        """The games chosen together, else the one below the cursor."""
        one = self.selected()
        return [self.games[key] for key in self.chosen] or ([one] if one is not None else [])

    # Another version --------------------------------------------------------------------------------

    def action_other_version(self, view: "GoldenGameScreen | None" = None) -> None:
        """t: the files the collection has of the game; the one chosen comes at the next F12."""
        from workbench_games_page import game_versions

        games = [view.game] if view is not None else self.selected_games()
        if len(games) != 1:
            self.app.notify(tr("version.one"), timeout=3)
            return
        self._look_at(games[0])
        if not self.versions and not self._read_versions(lambda: self.action_other_version(view)):
            return
        game = games[0]
        versions, problem = game_versions(self.root_folder, game, self.versions)
        if problem is not None:
            self.app.notify(tr(f"version.{problem}", name=game.name), timeout=5)
            return
        self.app.menu([(("* " if version.kept else "  ") + _plain(self.app, version.name), version.size,
                        lambda version=version: self._take_version(game, version, view)) for version in versions])

    def _look_at(self, game) -> None:
        """The versions of a game are read per platform; on the page of a device that is the game's own."""
        page = next((screen for screen in self.app.screen_stack if isinstance(screen, StationPage)), None)
        if self.device and page is not None and game.folder in page.rows:
            platform = page.rows[game.folder].platform
            if platform != self.platform:
                self.platform, self.versions, self._versions_read = platform, None, False

    def _read_versions(self, then) -> bool:
        """Reads them in the background and goes on with then; False meanwhile. True: there is nothing to read."""
        from workbench_gameview import versions_by_file

        if self.root_folder is None or self.platform is None or self.app.config_loader is None \
                or getattr(self, "_versions_read", False):
            return True
        self._versions_read = True
        root, platform, loader = self.root_folder, self.platform, self.app.config_loader
        self.app.notify(tr("version.reading"), timeout=2)

        def work() -> None:
            try:
                found = versions_by_file(root, platform, loader())
            except (OSError, ValueError):
                found = {}
            self.app.call_from_thread(read, found)

        def read(found) -> None:
            if platform == self.platform:
                self.versions = self.versions or found
            if self.is_attached:
                then()

        self.app.run_worker(work, thread=True, group="versions", exit_on_error=False)
        return False

    def _take_version(self, game, version, view) -> None:
        from workbench_games_page import choose_version

        try:
            changed = choose_version(self.root_folder, game, self.versions, version, self.app.config_loader())
        except (OSError, ValueError) as error:
            self.app.show_message("error", tr("version.button"), str(error))
            return
        if changed:
            self.changed = True
            self.app.refresh_golden_states({self.platform})
            self.fill()
            if not self.device:
                self.query_one("#golden-games-summary", Static).update(Text(self.summary_text(), style=self._yellow()))
            if view is not None:
                view.show(*self.game_blocks(game))
        self.app.notify(tr("version.done", file=version.name, name=game.name) if changed and game.leaving
                        else tr("version.back", name=game.name), timeout=5)

    def _below(self, action: str) -> None:
        """F12 and b: back to the folders, which do it."""
        page = next((screen for screen in reversed(self.app.screen_stack)
                     if isinstance(screen, StationPage)), None)
        if page is not None:
            self.dismiss(self.changed)
            self.app.call_after_refresh(getattr(page, action))

    def action_sync(self) -> None:
        self._below("action_sync")

    def action_export(self) -> None:
        self._below("action_export")

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        """A click on a column heading sorts by it; a second click turns the order round."""
        event.stop()
        self.sort_by(event.column_key.value)

    def sort_by(self, column: str) -> None:
        if column == self.sort_column:
            self.sort_descending = not self.sort_descending
        else:
            self.sort_column, self.sort_descending = column, column in self._FIRST_DOWN
        self.fill()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """A click on the highlighted game opens it, as Enter does."""
        event.stop()
        if self.is_active:
            self.action_open()

    def selected(self):
        try:
            table = self.query_one("#golden-games", DataTable)
        except Exception:  # noqa: BLE001 - not composed yet
            return None
        if not table.row_count:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return self.games.get(key)

    def action_open(self) -> None:
        """Enter: the highlighted game, as the game view of a platform shows one."""
        if self.filter_focused():  # Enter in the search: to the games
            self.action_leave_filter()
            return
        game = self.selected()
        if game is None:
            return
        self._look_at(game)
        self._open_game(game)
        if self.versions is None and self.root_folder is not None and self.platform is not None \
                and self.app.config_loader is not None:
            self._look_for_versions()

    def _open_game(self, game) -> None:
        self.app.push_screen(GoldenGameScreen(*self.game_blocks(game), self.folder, game, self))

    def game_blocks(self, game) -> tuple:
        from workbench_gameview import versions_of
        from workbench_golden import golden_game_blocks

        versions = versions_of(self.root_folder, game, self.versions) if self.versions else None
        return golden_game_blocks(game, self.golden, self.app.wanted(), versions)

    def _look_for_versions(self) -> None:
        """The other files of the platform's games in the collection, once per page, in the background."""
        from workbench_gameview import versions_by_file

        self.versions = {}
        root, platform, loader = self.root_folder, self.platform, self.app.config_loader

        def work() -> None:
            try:
                found = versions_by_file(root, platform, loader())
            except (OSError, ValueError):  # the view does without them
                return
            self.app.call_from_thread(show, found)

        def show(found) -> None:
            if self.versions or platform != self.platform:
                return  # t read them meanwhile, and may have changed one
            self.versions = found
            view = self.app.screen
            if isinstance(view, GoldenGameScreen) and view.owner is self:
                view.show(*self.game_blocks(view.game))

        self.app.run_worker(work, thread=True, group="versions", exit_on_error=False)

    def page_game(self, view: "GoldenGameScreen", step: int) -> bool:
        key = f"{view.game.folder}/{view.game.file}"
        at = self.order.index(key) + step if key in self.order else -1
        if not 0 <= at < len(self.order):
            return False
        table = self.query_one("#golden-games", DataTable)
        table.move_cursor(row=table.get_row_index(self.order[at]))
        view.game = self.games[self.order[at]]
        view.show(*self.game_blocks(view.game))
        return True

    def search_game(self, game, view: "GoldenGameScreen") -> None:
        """s in a game's view: the gaps come from the game picked at ScreenScraper. Its gamelist.xml gets it at the
        next F12, the page shows it at once, as with e."""
        from workbench_golden import take_gift

        def filled(gift) -> None:
            take_gift(game, gift)
            self.changed = True
            self.fill()
            view.dismiss()
            self._open_game(game)
            self.app.refresh_golden_states({game.source_folder})

        self.app.search_screenscraper(game.source_folder, game.source_rom, filled)

    def action_edit(self) -> None:
        """e: the form for the highlighted game's information (Merkliste 32)."""
        game = self.selected()
        if game is not None:
            self.edit_game(game)

    def edit_game(self, game, view: "GoldenGameScreen | None" = None) -> None:
        """The form for a game of the golden copy, filled with what the database knows about its file in the
        collection; saved there, the collection itself stays as it is. view: its view, shown again afterwards."""
        from workbench_golden import edit_golden_game, golden_game_info

        if self.root_folder is None:
            return
        info = golden_game_info(self.root_folder, game)
        if info is not None and info.get("kind") == "no_game":
            self.app.notify(tr("game.no_game"), timeout=3)
            return

        def save(screen: EditScreen) -> None:
            try:
                changed = edit_golden_game(self.root_folder, game, screen.values())
            except (OSError, ValueError) as error:
                self.app.show_message("error", tr("game.edit.error_title"), str(error))
                return
            screen.dismiss(changed)

        def closed(changed) -> None:
            if changed is None:
                return
            self.fill()
            self.app.notify(tr("game.edit.saved", count=len(changed)) if changed else tr("game.edit.unchanged"),
                            timeout=3)
            if view is not None:  # its view again, with what was saved
                view.dismiss()
                self._open_game(game)

        self.app.push_form(EditScreen(game.file, info if info is not None else dict(game.info), save), closed)

    def action_close(self) -> None:
        if not self.from_hit:
            if self.pattern:  # first all games again
                self.action_leave_filter(clear=True)
                return
            if self.clear_filters():
                return
        self.dismiss(self.changed)

    def action_rename_file(self) -> None:
        """F2: the name the highlighted game's file gets in the golden copy (Merkliste 94). Only planned; the
        next F12 renames it there, the collection stays as it is. An empty name takes it back."""
        from workbench_golden import plan_file_name

        game = self.selected()
        if game is None or self.root_folder is None:
            return
        title = tr("filename.title")

        def named(new) -> None:
            if new is None or new.strip() == game.file:
                self.app.notify(tr("rename.cancelled"), timeout=3)
                return
            problem = plan_file_name(self.root_folder, game, new)
            if problem:
                self.app.show_message("info", title, problem)
                return
            self.app.notify(tr("filename.planned", old=game.file, new=new.strip()) if new.strip()
                            else tr("filename.taken_back", old=game.file), timeout=4)

        self.app.push_screen(NameScreen(title, tr("filename.prompt", name=game.file), game.file), named)

    def action_number(self) -> None:
        """#: the list number in front of the name stays or goes, for this game or all of its folder in the
        collection (Merkliste 146). Only planned; the next F12 does it."""
        from workbench_numbers import apply_choice, choice_question, number_choice

        game = self.selected()
        if game is None or self.root_folder is None:
            return
        choice = number_choice(self.root_folder, game, self.app.config_loader())
        if choice is None:
            self.app.notify(tr("number.none", name=game.file), timeout=4)
            return

        def answered(answer) -> None:
            self.app.notify(apply_choice(self.root_folder, game, choice, answer) if answer
                            else tr("number.cancelled"), timeout=4)

        text, buttons = choice_question(game, choice)
        self.app.ask("question", tr("number.title"), text, buttons, "game", answered)

    def action_lock(self) -> None:
        self._lock(True)

    def action_unlock(self) -> None:
        self._lock(False)

    def _lock(self, locked: bool) -> None:
        """x locks the games chosen (Merkliste 29), k frees them; light grey while they are locked. With a profile
        chosen x leaves them out of the profile and k brings them in (Merkliste 153)."""
        from workbench_games_page import take_games

        games = self.selected_games()
        if not games or self.root_folder is None:
            return
        changed, text = take_games(self.root_folder, self.page, games, not locked)
        if changed:
            self.changed = True
            self.fill()
        self.app.notify(text, timeout=3)

    def action_as_rules(self) -> None:
        """r on a device's page: what k and x said about the games chosen is taken back."""
        from workbench_profiles import choose_by_hand

        if not self.device:
            return
        games = [game for game in self.selected_games() if game.choice is not None and game.choice.by_hand is not None]
        if games:
            choose_by_hand(self.root_folder, self.page.selection, [game.choice for game in games], None)
            for game in games:
                game.reason = game.choice.reason
            self.changed = True
            self.fill()
        self.app.notify(tr("devices.as_rules_done", games=workbench_way.counted("way.games", len(games))), timeout=4)

    def action_show_keys(self) -> None:
        self.app.push_screen(KeysScreen("games_profile" if self.device else "games", True))

    def action_open_folder(self) -> None:
        from workbench_golden import open_in_file_manager

        if self.folder is None:
            return
        error = open_in_file_manager(self.folder)
        self.app.notify(tr("golden.view.open_failed", folder=self.folder, error=error) if error
                        else tr("golden.view.opened", folder=self.folder), timeout=4)


class GoldenGameScreen(InfoScreen):
    """Enter on a game of the golden copy: its file, where it came from, its gamelist entry and media; Enter, g, q
    or Esc go back to the games, o opens the folder; x or the button excludes it from every export, k allows it."""

    BINDINGS = [Binding("escape,q,Q,g,G,enter", "close", show=False), Binding("o,O", "open_folder", show=False),
                Binding("x,X", "exclude(True)", show=False), Binding("k,K", "exclude(False)", show=False),
                Binding("t,T", "other_version", show=False),
                Binding("e,E", "edit_golden", show=False), Binding("f1,question_mark", "show_keys", show=False)]

    def __init__(self, title: str, subtitle: str, blocks: list, folder, game=None, owner=None):
        super().__init__("golden_game", title, subtitle, blocks, owner is not None and owner.from_hit)
        self.folder = folder
        self.game, self.owner = game, owner  # e: the form, through the games' page it was opened from

    def station(self) -> str:
        return self.owner.station() if self.owner is not None else workbench_way.GOLDEN

    def compose(self) -> ComposeResult:
        yield from super().compose()
        button = Button(self._export_label(), id="game-export", compact=True)
        button.can_focus = False  # Enter goes back to the games, also after a click on it
        yield button

    def action_close(self) -> None:
        self.dismiss(None)
        if self.found and self.app.screen is self.owner:
            self.owner.action_close()

    def action_in_list(self) -> None:
        if self.found:
            self.owner.from_hit = False
            self.dismiss(None)

    def _export_label(self) -> str:
        return tr("game.view.allow" if self.game is not None and self.game.locked else "game.view.exclude")

    def show(self, title: str, subtitle: str, blocks: list) -> None:
        super().show(title, subtitle, blocks)
        if self.is_attached:
            self.query_one("#game-export", Button).label = self._export_label()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "game-export":
            return  # the page's other button: InfoScreen
        event.stop()
        if self.game is not None:
            self.action_exclude(not self.game.locked)

    def action_exclude(self, exclude: bool) -> None:
        """No export takes this game, or all may again (Merkliste 168)."""
        from workbench_golden import exclude_game

        if self.game is None or self.owner is None or self.owner.root_folder is None:
            return
        changed, text = exclude_game(self.owner.root_folder, self.game, exclude)
        if changed:
            self.owner.changed = True
            self.owner.fill()
            self.show(*self.owner.game_blocks(self.game))
        self.app.notify(text, timeout=3)

    def action_other_version(self) -> None:
        if self.game is not None and self.owner is not None:
            self.owner.action_other_version(self)

    def action_edit_golden(self) -> None:
        if self.game is not None and self.owner is not None:
            self.owner.edit_game(self.game, self)

    def action_open_folder(self) -> None:
        GoldenScreen.action_open_folder(self)

    def page(self, step: int) -> bool:
        return self.owner is not None and self.owner.page_game(self, step)

    def action_search(self) -> None:
        if self.game is not None and self.owner is not None:
            self.owner.search_game(self.game, self)


class StationPage(PlatformFilter, Page):
    """What the pages Golden Copy and Devices share: the buttons above the table, the work that runs meanwhile and the
    status line, which shows how far it is."""

    FILTER_TABLE = "#golden-table"
    BUTTONS: dict = {}  # the buttons of the page, as the window has them above the table (Merkliste 103); the keys stay

    def __init__(self, root, rows, golden):
        super().__init__()
        self.root_folder = root
        self.rows = {row.name: row for row in rows}
        self.golden = golden
        self.busy = False  # something runs: no key acts meanwhile (Merkliste 37, 38)
        self.scrape_stop = None  # set while ScreenScraper is asked: the button stops it

    def _heading(self) -> Text:
        colors = _WAY_16 if getattr(self.app, "colors16", False) else _WAY
        return Text(workbench_way.title(self.station()), style=f"bold {colors[self.station()]}")

    def after_work(self) -> None:
        """Something that ran in the background is done."""

    def show_status(self, text: str) -> None:
        self.query_one("#status", Static).update(text)

    def action_sync(self) -> None:
        """F12 here too; the page stays and shows the progress (Merkliste 247)."""
        if not self.busy and not self.app.deleting:
            self.app.build_golden(self)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = self.BUTTONS.get(event.button.id)
        if action is not None:
            event.stop()
            getattr(self, f"action_{action}")()

    def _set_busy(self, busy: bool) -> None:
        """While something runs: the buttons greyed out, the keys without effect (Merkliste 37, 38)."""
        self.busy = busy
        try:
            for button in self.query("#golden-buttons > Button"):
                button.disabled = busy and not (button.id == "golden-scrape" and self.scrape_stop is not None)
        except Exception:  # noqa: BLE001 - not composed (yet)
            pass

    def _working(self, text: str) -> None:
        """Something runs: the whole status line says so in the warning color, not only the text (Merkliste 228)."""
        if self.is_attached:
            status = self.query_one("#status", Static)
            status.add_class("working")
            status.update(text)

    def _at_rest(self) -> None:
        status = self.query_one("#status", Static)
        status.remove_class("working")
        status.update(self._status_text())

    def _at_work(self, stop, banner: str, work, finished) -> None:
        """work(report) in a thread; the status line shows how far it is, the button stops it (stop None: nothing
        does), all else waits."""
        app, last = self.app, 0.0
        button = self.query_one("#golden-scrape", Button) if stop is not None else None
        watch = app.device_watch()
        watch.cancel()  # looks after the devices: not beside other work
        self.scrape_stop = stop
        app.deleting = True  # nothing closes the program or changes the collection meanwhile
        if stop is not None:
            button.label = tr("scrape.stop")
        self._set_busy(True)
        self._working(banner)
        if stop is not None:
            self.set_focus(button)

        def report(text: str, done: int, total: int) -> None:
            nonlocal last
            now = time.monotonic()
            if (done in (0, total) or now - last >= DELETE_REDRAW) and not (
                    stop is not None and stop.is_set()):
                last = now
                app.call_from_thread(self._working, text)

        def run() -> None:
            try:
                watch.stop()  # no file is open any more when something is written
                result, error = work(report), None
            except Exception as problem:  # noqa: BLE001 - the page must not stay locked, whatever happens
                result, error = None, str(problem) or type(problem).__name__
            app.call_from_thread(done, result, error)

        def done(result, error) -> None:
            self.scrape_stop = None
            app.deleting = False
            if button is not None:
                button.label = tr("scrape.button")
            self._set_busy(False)
            self._at_rest()
            self.set_focus(self.query_one("#golden-table", DataTable))
            finished(result, error)
            self.after_work()

        app.run_worker(run, thread=True, group="scraper", exit_on_error=False)

    def _wrap_buttons(self) -> None:
        """The buttons in as many columns as the terminal is wide, the rest on a further line (as the overview)."""
        OverviewScreen.wrap(self.query("#golden-buttons"))

    def on_resize(self, _event) -> None:
        self.call_after_refresh(self._wrap_buttons)


class GoldenOverviewScreen(StationPage):
    """g in the overview: the golden copy in yellow, one row per folder (where it came from, game files, size,
    media, gamelist.xml, state); Enter shows a folder's files, o opens it, g, q or Esc go back; b and p lead to the
    devices."""

    BINDINGS = [Binding("escape,q,Q,g,G", "close", show=False), Binding("enter", "open", show=False, priority=True),
                Binding("o,O", "open_folder", show=False), Binding("p,P,b,B", "export", show=False),
                Binding("plus,insert", "new_device", show=False),
                Binding("x,X,k,K", "take", show=False),
                Binding("l,L", "app.open_filters", show=False), Binding("f12", "sync", show=False)]
    COLUMNS = ("folder", "sources", "games", "size", "media", "complete", "gamelist", "state")
    FILTER_STORE = "_golden_pattern"
    FILTER_HINT = "way.search_golden"
    PLACE = "golden"

    TOTAL = "*total*"
    LINE = "*line*"
    _TITLE_WIDTH = OverviewScreen._TITLE_WIDTH

    def refill(self) -> None:
        """Something else is typed: as in the overview."""
        from workbench_golden import folder_matches

        self.fill()
        row = self.selected()
        if not self.found.games or (row is not None and self.pattern.strip() and folder_matches(row, self.pattern)):
            return
        table = self.query_one("#golden-table", DataTable)
        first = workbench_search.first_row(self.found, self.order,
                                           lambda name: self.pattern.strip()
                                           and folder_matches(self.rows[name], self.pattern))
        if first is not None:
            table.move_cursor(row=table.get_row_index(first))

    def selected_game(self):
        """The found game the cursor stands on; None on every other row."""
        return self.found.rows().get(_cursor_key(self.query_one("#golden-table", DataTable)))

    BUTTONS = {"golden-open": "open", "golden-scrape": "scrape", "golden-more": "more", "golden-next": "next"}

    def __init__(self, root, rows, golden):
        super().__init__(root, rows, golden)
        self.found = workbench_search.Found()  # the games the search shows below their folders (P4)

    def station(self) -> str:
        return workbench_way.GOLDEN

    def _to_sync(self) -> int:
        return sum(row.state in ("outdated", "scraped") for row in self.rows.values())

    def _waits_for_sync(self) -> bool:
        """Every folder is up to date, but a collection only for information was just included (Merkliste 307)."""
        return bool(self.rows) and not self._to_sync() and workbench_way.waiting(self.app.way_facts())

    def action_export(self) -> None:
        """b, p and the blue button: to the devices, and without one to the form that makes it (Merkliste 217)."""
        if self.busy or self.app.deleting:
            return
        page = self.app.show_devices(self)
        if not page.profiles:
            self.app.call_after_refresh(page.action_new_profile)

    def action_new_device(self) -> None:
        if not self.busy and not self.app.deleting:
            page = self.app.show_devices(self)
            self.app.call_after_refresh(page.action_new_profile)

    def action_take(self) -> None:
        """x and k are for single games."""
        self.app.notify(tr("profile.hand_choose"), timeout=4)

    def _yellow(self) -> str:
        return "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"

    def compose(self) -> ComposeResult:
        yield from page_top(self.app, self.station())
        yield from self.filter_row()
        with Horizontal(id="overview-head"):
            yield Static(self._heading(), id="golden-title")
            with Horizontal(id="golden-buttons"):
                yield Button(tr("overview.open"), id="golden-open", compact=True)
                yield Button(tr("scrape.button"), id="golden-scrape", compact=True)
                yield Button(tr("way.more"), id="golden-more", compact=True)
                yield Button("", id="golden-next", compact=True)
        yield Table(id="golden-table", cursor_type="row", zebra_stripes=False)
        yield ShortKeys("golden", id="overview-keys")
        yield Static(self._status_text(), id="status", classes="golden-bar", markup=False)

    def _show_next_step(self) -> None:
        """The colored button: sync what is not up to date, else export."""
        number, waits = self._to_sync(), self._waits_for_sync()
        button = self.query_one("#golden-next", Button)
        button.label = Text(_with_key(_plain(self.app, workbench_way.counted("way.update", number)), "F12") if number
                            else _with_key(tr("keys.short.cleanup_all"), "F12") if waits
                            else _with_key(tr("profile.export").rstrip("."), "b"))
        button.set_class(bool(number) or waits, "next-golden")
        button.set_class(not number and not waits, "next-devices")
        self.call_after_refresh(self._wrap_buttons)

    def action_next(self) -> None:
        if self._to_sync() or self._waits_for_sync():
            self.action_sync()
        else:
            self.action_export()

    def set_rows(self, rows) -> None:
        """New numbers (after F12): the page stays, with the same folder chosen."""
        self.rows = {row.name: row for row in rows}
        self.fill()
        self._at_rest()

    def action_more(self) -> None:
        if self.busy or self.app.deleting:
            return
        self.app.menu([(tr("way.open_folder"), "o", self.action_open_folder),
                       (tr("keys.short.cleanup_all"), "F12", self.action_sync),
                       (tr("profile.export"), "b", self.action_export)])

    def on_mount(self) -> None:
        self.fill()
        self.query_one("#golden-table", DataTable).focus()
        if not self.rows:
            self.app.notify(tr("golden.overview.empty"), timeout=6)

    def fill(self) -> None:
        """The rows by manufacturer."""
        from workbench_golden import complete_of, megabytes
        from workbench_platforms import group_rows

        _show_filters(self, self.filters)
        table = self.query_one("#golden-table", DataTable)
        row, game = self.selected(), self.selected_game()
        self.found, names = workbench_search.shown_golden(self.rows, self.pattern, self.filters)
        shown = [folder for folder in self.rows.values() if folder.name in names]
        table.clear(columns=True)
        columns = self.COLUMNS
        for column in columns:
            table.add_column(tr(f"golden.overview.{column}"), key=column)
        yellow = self._yellow()
        self.order = []  # the folders as shown
        for label, members in group_rows(shown, by_year=True):
            # The manufacturer's heading with the group's sums, as in the overview; its folders below it,
            # oldest console first.
            heading = {"folder": _padded(label, style=f"bold {yellow}"),  # the golden copy's color
                       "games": _padded(str(sum(folder.games for folder in members)), justify="right", style="bold"),
                       "size": _padded(megabytes(sum(folder.size for folder in members)), justify="right", style="bold"),
                       "media": _padded(str(sum(folder.media for folder in members)), justify="right", style="bold"),
                       "complete": _padded(_percent(complete_of(members)), justify="right", style="bold")}
            table.add_row(*(heading.get(column, _padded("")) for column in columns), key=self.MAKER + label)
            for folder in members:
                self._add_folder(table, columns, folder)
                self.order.append(folder.name)
                for found in self.found.games.get(folder.name, ()):  # what the search found in it (P4)
                    table.add_row(*(_found_title(self, found.title, "    ") if column == "folder" else
                                    _padded(megabytes(found.size) if column == "size" else "", justify="right")
                                    for column in columns), key=found.row)
                if folder.name in self.found.more:
                    text = "    " + _plain(self.app, tr("search.more", number=_count(self.found.more[folder.name])))
                    table.add_row(*(_padded(text if column == "folder" else "", style="#888888")
                                    for column in columns), key=workbench_search.more_row(folder.name))
        self._totals(table, columns, shown)
        stay = game.row if game is not None and game.row in self.found.rows() else (
            game.platform if game is not None else row.name if row is not None else None)
        if stay is not None and (stay in self.order or game is not None and stay == game.row):
            table.move_cursor(row=table.get_row_index(stay))
        elif self.order:  # the first folder, not its manufacturer's heading
            table.move_cursor(row=table.get_row_index(self.order[0]))
        if not self.busy and not self.app.deleting:
            self.query_one("#status", Static).update(self._status_text())
        self._show_next_step()
        self.query_one(WayRow).show(self.station())  # states or profiles may have changed

    MAKER = "*maker*"  # + the manufacturer's label: the heading row of a group

    def _add_folder(self, table, columns, folder) -> None:
        from workbench_golden import megabytes

        style = _blue(self.app) if folder.state in ("outdated", "scraped") else ""  # Merkliste 205
        size = megabytes(folder.size)
        cells = dict(folder=_padded("  " + folder.name, style=f"bold {style}".strip()),
                     sources=_padded(", ".join(_shown_key(key) for key in folder.sources), style=style),
                     games=_padded(str(folder.games), justify="right", style=style),
                     size=_padded(size, justify="right", style=style),
                     media=_padded(str(folder.media), justify="right", style=style),
                     complete=_padded(_percent(folder.complete), justify="right", style=style),
                     gamelist=_padded(tr("golden.overview.yes") if folder.gamelist else "-", style=style),
                     state=_padded(tr(f"overview.golden.{folder.state}") if folder.state else "", style=style))
        table.add_row(*(cells[column] for column in columns), key=folder.name)

    def _totals(self, table, columns, rows) -> None:
        from workbench_golden import complete_of, megabytes

        totals = {"folder": _padded(tr("overview.total"), style="bold"),
                  "games": _padded(str(sum(folder.games for folder in rows)), justify="right", style="bold"),
                  "size": _padded(megabytes(sum(folder.size for folder in rows)), justify="right", style="bold"),
                  "media": _padded(str(sum(folder.media for folder in rows)), justify="right", style="bold"),
                  "complete": _padded(_percent(complete_of(rows)), justify="right", style="bold")}
        if self.found.total:  # while searching: what was found (Merkliste 273)
            totals = {"folder": _padded(tr("overview.found"), style="bold"),
                      "games": _padded(str(self.found.total), justify="right", style="bold"),
                      "size": _padded(megabytes(self.found.size), justify="right", style="bold")}
        cells = [totals.get(column, _padded("")) for column in columns]
        # A line above the total, as in the overview (Merkliste 252): as wide as each column's widest entry.
        dash = "-" if getattr(self.app, "ascii", False) else "─"
        widths = [max(cell_len(cell.plain.strip()) if column != "folder" else cell_len(cell.plain) - 2
                      for cell in (*table.get_column(column), total, Text(f' {table.columns[ColumnKey(column)].label} ')))
                  for column, total in zip(columns, cells)]
        table.add_row(*(_padded(dash * width, style="#888888") for width in widths), key=self.LINE)
        table.add_row(*cells, key=self.TOTAL)

    def selected(self):
        table = self.query_one("#golden-table", DataTable)
        if not table.row_count:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return self.rows.get(key)

    def action_scrape(self) -> None:
        """Scrape... (Merkliste 163): what the kept games lack comes from ScreenScraper, after a question that
        names the games and the requests; during the run the button stops it."""
        if self.scrape_stop is not None:
            self.scrape_stop.set()
            self.query_one("#golden-scrape", Button).disabled = True
            self._working(tr("scrape.stopping"))
            return
        if self.busy or self.app.deleting:
            return
        self.app.screenscraper_logins(self._scrape_scope)

    def _scrape_scope(self, logins) -> None:
        row = self.selected()
        one = [(tr("scrape.only", folder=row.name), row.name)] if row is not None else []
        self.app.ask("question", "ScreenScraper", tr("scrape.scope"),
                     [*one, ("scrape.all", ""), ("settings.cancel", None)], row.name if row is not None else "",
                     lambda only: self._scrape(logins, only) if only is not None else None)

    def _scrape(self, logins, only: str) -> None:
        from workbench_scrape_run import error_text, load_check, load_choice, prepare_run, run_scrape
        from workbench_screenscraper import LOGIN, Client

        app, title, root = self.app, "ScreenScraper", self.root_folder
        try:
            config = app.config_loader()
        except (OSError, ValueError) as error:
            app.show_message("error", tr("window.analysis_failed_title"), str(error))
            return
        wanted, language = load_choice(app.settings_path)
        stop = threading.Event()
        client = Client(*logins, stop=stop)

        def planned(plan, error) -> None:
            if error is not None and error == error_text(LOGIN):  # ask for the account, then go on (Merkliste 246)
                app.screenscraper_logins(lambda again: self._scrape(again, only), error)
            elif error is not None:
                app.show_message("error", title, error)
            elif plan is None or stop.is_set():
                return
            elif not plan.jobs:
                app.show_message("info", title, "\n".join([tr("scrape.nothing"), *plan.left_out()]))
            else:
                app.ask("question", title, plan.message(), (("scrape.start", True), ("settings.cancel", False)), True,
                        lambda yes: start(plan) if yes else None)

        def start(plan) -> None:
            folders = {job.folder for job in plan.jobs}
            self._at_work(stop, tr("scrape.patience"), lambda report: run_scrape(plan, client, config, report, stop),
                          lambda outcome, error: finished(folders, outcome, error))

        def finished(folders, outcome, error) -> None:
            if outcome is not None:  # after an error all of them: the games filled before it are in the database
                folders = {folder for folder, _rom in [*outcome.filled, *outcome.no_games]}
            app.refresh_golden_states(folders)
            if error is not None:
                app.show_message("error", title, error)
            else:
                app.show_message("warning" if outcome.error or outcome.disk_error else "info", title, outcome.message())

        check = load_check(app.settings_path)
        self._at_work(stop, tr("scrape.connecting"), lambda report: prepare_run(
            root, config, client, wanted, language, only or None, report, check), planned)

    def _status_text(self) -> str:
        rows = list(self.rows.values())
        if self.pattern.strip():
            return workbench_search.status(self.found, len(self.order))
        return (tr("golden.overview.status", folders=len(rows), files=sum(row.games for row in rows))
                if rows else tr("golden.overview.empty"))

    def action_close(self) -> None:
        if self.busy:
            return
        if self.pattern:  # first all folders again
            self.action_leave_filter(clear=True)
            return
        if self.clear_filters():
            return
        self.dismiss(None)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """A double click opens the folder, as in the overview (Merkliste 221): the first click moves the cursor
        there, the second selects the row. Enter comes as the binding."""
        event.stop()
        if self.is_active:  # a third click must not open it twice (Merkliste 227)
            self.action_open()

    def action_open(self) -> None:
        """Enter: the games of the highlighted folder in columns; with a profile those it leaves out are grey."""
        if self.busy:
            return
        if self.filter_focused():  # Enter in the filter: to the table
            self.action_leave_filter()
            return
        from workbench_golden import golden_page

        row, game = self.selected(), self.selected_game()
        key = _cursor_key(self.query_one("#golden-table", DataTable)) or ""
        if game is not None:
            row = self.rows[game.platform]
        elif workbench_search.is_more_row(key):
            row = self.rows[workbench_search.more_platform(key)]
        if row is None:
            return
        self.app.open_games(golden_page(self.root_folder, row.platform, row.state), self.golden, self.root_folder,
                            f"{game.folder}/{game.file}" if game is not None else None)

    def action_open_folder(self) -> None:
        if self.busy:
            return
        from workbench_golden import open_in_file_manager

        row = self.selected()
        folder = self.golden / row.name if row is not None else self.golden
        error = open_in_file_manager(folder)
        self.app.notify(tr("golden.view.open_failed", folder=folder, error=error) if error
                        else tr("golden.view.opened", folder=folder), timeout=4)


class DevicesScreen(StationPage):
    """The station Devices (P6, step 5), in blue: a row per device with whether it is online, its games and its state;
    below it what goes along, what the next export changes and how full the card is. Enter shows the games of a
    device, + makes one, e edits it, Del deletes it, b exports it; g leads to the golden copy, q or Esc go back. The
    states come from workbench_devices.Watch, which works in the background."""

    BINDINGS = [Binding("escape,q,Q", "close", show=False), Binding("enter", "open", show=False, priority=True),
                Binding("g,G", "golden", show=False), Binding("p,P", "next_device", show=False),
                Binding("plus,insert", "new_profile", show=False), Binding("e,E", "edit_profile", show=False),
                Binding("delete", "delete_profile", show=False), Binding("b,B", "export", show=False),
                Binding("r,R", "check_again", show=False), Binding("x,X,k,K", "take", show=False),
                Binding("o,O", "open_folder", show=False), Binding("f12", "sync", show=False)]
    COLUMNS = ("device", "online", "system", "target", "games", "size", "state")
    FILTER_STORE = "_devices_pattern"
    FILTER_HINT = "way.search_devices"
    PLACE = "devices"
    BUTTONS = {"golden-new": "new_profile", "golden-edit": "edit_profile", "golden-more": "more",
               "golden-next": "export"}
    LOW = 28  # lines of a terminal below which the table needs them more than the details

    def __init__(self, root, rows, golden):
        from workbench_profiles import load_profiles

        super().__init__(root, rows, golden)
        self.profiles = load_profiles(root)
        self.found: dict = {}  # name -> the games of the device the search found
        self.now = None  # the export that runs or has just ended (workbench_export.ExportNow, Merkliste 287)
        self._seen = -1

    def station(self) -> str:
        return workbench_way.DEVICES

    def compose(self) -> ComposeResult:
        yield from page_top(self.app, self.station())
        with Horizontal(id="platform-filter-row"):  # devices have no filters
            yield FilterInput(self.pattern, placeholder=self._filter_hint(), id="platform-filter", select_on_focus=True)
            yield Static("/", classes="filter-key", markup=False)
        with Horizontal(id="overview-head"):
            yield Static(self._heading(), id="golden-title")
            with Horizontal(id="golden-buttons"):
                yield Button(_with_key(tr("profile.new"), "+"), id="golden-new", compact=True)
                yield Button(_with_key(tr("profile.edit").rstrip("."), "e"), id="golden-edit", compact=True)
                yield Button(tr("way.more"), id="golden-more", compact=True)
                yield Button("", id="golden-next", classes="next-devices", compact=True)
        yield Table(id="golden-table", cursor_type="row", zebra_stripes=False)
        with Horizontal(id="device-details"):
            yield Static("", id="device-what")
            yield Static("", id="device-next")
        yield Static("", id="device-now")  # an export that runs (Merkliste 287); a low terminal has it instead of them
        yield Static("", id="device-bar")
        yield Static("", id="device-room")  # what the table does not need stays free below
        yield ShortKeys("devices", id="overview-keys")
        yield Static("", id="status", classes="devices-bar", markup=False)

    def on_mount(self) -> None:
        self.fill()
        self.query_one("#golden-table", DataTable).focus()
        self.check()
        self.set_interval(0.25, self._poll)

    def on_unmount(self) -> None:
        self.app.device_watch().cancel()

    def on_resize(self, event) -> None:
        super().on_resize(event)
        self.call_after_refresh(self.fill)  # the target's column takes what is left

    # What is known ---------------------------------------------------------------------------------

    def check(self, only: str | None = None) -> None:
        """Looks at all devices anew in the background, or at one; only "": those not known yet."""
        try:
            config = self.app.config_loader()
        except (OSError, ValueError) as error:
            self.app.notify(str(error), severity="error", timeout=8)
            return
        overview = next((screen for screen in self.app.screen_stack if isinstance(screen, OverviewScreen)), None)
        self.app.device_watch().start(self.profiles, config, overview.rows.values() if overview is not None else None, only)

    def _poll(self) -> None:
        watch = self.app.device_watch()
        if watch.version != self._seen and self.app.screen is self:
            self._seen = watch.version
            self.fill()
        elif self.now is not None and not self.now.finished:
            self.show_chosen()

    def follow(self, now) -> None:
        """An export begins: it is shown below the table until something else is done here; None: no more."""
        self.now = now
        self.fill()

    def _now_here(self):
        """The export of the device the cursor stands on, or None."""
        profile = self.profile
        return self.now if self.now is not None and profile is not None and self.now.name == profile.name else None

    def after_work(self) -> None:
        self.check("")

    def set_rows(self, rows) -> None:
        """New numbers (after F12): every device is compared again."""
        self.rows, self.now = {row.name: row for row in rows}, None
        self.check()

    @property
    def profile(self):
        """The profile of the device the cursor stands on."""
        try:
            key = _cursor_key(self.query_one("#golden-table", DataTable)) or ""
        except Exception:  # noqa: BLE001 - not composed (yet)
            return None
        return next((profile for profile in self.profiles
                     if key == self._key(profile) or key.startswith(self._key(profile) + "/")), None)

    @property
    def device(self):
        profile = self.profile
        return self.app.device_watch().devices.get(profile.name) if profile is not None else None

    @staticmethod
    def _key(profile) -> str:
        return "device:" + profile.name

    # The table -------------------------------------------------------------------------------------

    def refill(self) -> None:
        self.fill()

    def fill(self) -> None:
        from workbench_devices import (Device, connection, connection_text, find, gigabytes, reached_text, sign,
                                       state_text)
        from workbench_export import backend_label

        if not self.is_attached:
            return
        app, table = self.app, self.query_one("#golden-table", DataTable)
        ascii_only, watch = getattr(app, "ascii", False), app.device_watch()
        cursor, at = _cursor_key(table), table.cursor_coordinate.row
        devices = [(profile, watch.devices.get(profile.name) or Device(profile.name)) for profile in self.profiles]
        shown, self.found, total = find(devices, self.pattern)
        reached = reached_text(device for _profile, device in devices) if app.size.width >= 120 else ""
        heading = self._heading()
        if reached:  # a narrower terminal has no room for it beside the buttons (Merkliste 294)
            heading.append(f"  {len(devices)} · {reached}", style="not bold #888888")
        self.query_one("#golden-title", Static).update(heading)
        colors16 = getattr(app, "colors16", False)
        looks = {"network": _green(app), "drive": _green(app), "card": _WAY_16["golden"] if colors16 else _WAY["golden"],
                 "other": "#ff5555" if colors16 else "#ff8c1a"}
        lines, reached_by = [], {}  # (key, cells, style); key -> the color of its connection
        for profile, device in shown:
            reached_by[self._key(profile)] = looks.get(connection(device))
            style = "#888888" if device.online is False or device.other else "bold" if device.known and device.changes else ""
            known = device.games is not None
            waiting = "..." if ascii_only else "…"
            lines.append((self._key(profile), {
                "device": profile.name, "online": f"{sign(device, ascii_only)} {connection_text(device)}".strip(),
                "system": backend_label(profile.backend),
                "target": device.target, "games": _count(device.games) if known else waiting,
                "size": gigabytes(device.size) if known else waiting, "state": state_text(device, self.now)}, style))
            for folder, rom in self.found.get(profile.name, ()):
                lines.append((f"{self._key(profile)}/{folder}/{rom}",
                              {"device": _plain(app, f"  {folder} · {PurePosixPath(rom).stem}")}, ""))
        titles = {column: tr(f"devices.column.{column}") for column in self.COLUMNS}
        # The table puts a space on either side, and _padded one more around a cell; 8: those of the target, the
        # margin and the scroll bar.
        widths = {column: max(cell_len(titles[column]) + 2, *(cell_len(cells.get(column, "")) + 4
                                                              for _key, cells, _style in lines), 0)
                  for column in self.COLUMNS if column != "target"}
        room = (app.size.width or 80) - sum(widths.values()) - 8
        table.clear(columns=True)
        columns = [column for column in self.COLUMNS if column != "target" or room >= 12]  # else it stands below only
        if room < 0:  # the state stays visible: first the size goes, then long names are shortened
            columns.remove("size")
            room += widths["size"]
        named = max(widths["device"] - 4 + min(room, 0), 12)
        for column in columns:
            table.add_column(Text(titles[column], justify="right" if column in ("games", "size") else "left"), key=column)
        for key, cells, style in lines:
            row = []
            for column in columns:
                text = cells.get(column, "")
                if column == "target" and cell_len(text) > room:
                    text = set_cell_size(text, room - 3).rstrip() + "..."
                elif column == "device" and cell_len(text) > named:
                    text = set_cell_size(text, named - 3).rstrip() + "..."
                color = f"bold {reached_by[key]}" if column == "online" and reached_by.get(key) else style
                row.append(_padded(text, style=color, justify="right" if column in ("games", "size") else "left"))
            table.add_row(*row, key=key)
        table.styles.max_height = max(len(lines) + 2, 4)  # no higher than its rows need (Merkliste 287)
        keys = [key for key, _cells, _style in lines]
        if keys:
            table.move_cursor(row=keys.index(cursor) if cursor in keys else min(at, len(keys) - 1))
        self._found_text = tr("devices.found", devices=workbench_way.counted("way.profiles", len(shown)),
                              games=workbench_way.counted("way.games", total)) if self.pattern.strip() else ""
        self.show_chosen()
        self.query_one(WayRow).show(self.station())

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self.show_chosen()

    def _status_text(self) -> str:
        from workbench_devices import place_text, status_text

        device = self.device
        if getattr(self, "_found_text", ""):
            return self._found_text
        if device is None:
            return "" if self.profiles else tr("way.profiles_none")
        if device.online is False or device.other:
            return _plain(self.app, f"{device.name}: {place_text(device)}")
        return _plain(self.app, " · ".join(text for text in (status_text(device), place_text(device)) if text))

    def show_chosen(self) -> None:
        """Below the table and on the button: the device of the cursor."""
        from workbench_devices import export_lines, export_rows, next_export, next_title, rules

        profile, device = self.profile, self.device
        button = self.query_one("#golden-next", Button)
        name = profile.name if profile is not None else ""
        button.label = Text(_with_key(tr("devices.update", name=name if len(name) <= 24 else name[:21] + "..."), "b"))
        button.display = profile is not None
        button.disabled = self.busy or device is None or not device.online
        self.query_one("#golden-edit", Button).disabled = self.busy or profile is None
        if not self.busy and not self.app.deleting:
            self.show_status(self._status_text())
        what, following, line = (self.query_one(f"#device-{part}", Static) for part in ("what", "next", "bar"))
        room = self.app.size.height >= self.LOW
        if self.now is not None and self.now.finished and profile is not None and self.now.name != profile.name:
            self.now = None  # the result was read
        now, block = self._now_here(), self.query_one("#device-now", Static)
        block.display = now is not None
        line.set_class(now is not None, "below")
        if now is not None:
            block.update(self._now_text(now, room))
        both = now is None or device is not None and self.app.size.height >= 28 + max(  # 28: all around, with both bars
            len(rules(profile, device)), len(next_export(device))) + len(export_rows(now)) + len(export_lines(now))
        self.query_one("#device-details").display = both and (room or not self.profiles)
        line.display = device is not None and room
        if device is None:
            what.update(Text("" if self.profiles else _plain(self.app, tr("devices.empty")), style="#aaaaaa"))
            following.update("")
        else:
            what.update(self._block(tr("devices.what"), rules(profile, device)))
            following.update(self._block(next_title(device, now), next_export(device)))
            line.update(self._bar(device))
        self.call_after_refresh(self._wrap_buttons)

    def _block(self, title: str, rows) -> Text:
        text = Text(title, style=f"bold {_blue(self.app)}")
        width = max(cell_len(name) for name, _value in rows) + 2
        for name, value in rows:
            if not name:  # a warning
                text.append("\n" + _plain(self.app, value), style=f"bold {_red(self.app)}")
                continue
            text.append("\n" + set_cell_size(name, width), style="not bold #888888")
            text.append(_plain(self.app, value), style="not bold #ffffff")
        return text

    def _now_text(self, now, with_bars: bool) -> Text:
        """How far the export is; a low terminal shows only the numbers (Merkliste 287)."""
        from workbench_devices import export_lines, export_rows, export_title

        ascii_only = getattr(self.app, "ascii", False)
        color = _blue(self.app) if not now.finished else "#ffffff" if now.step == "part" else _green(self.app)
        text = Text(_plain(self.app, export_title(now)), style=f"bold {color}")
        rows, lines = export_rows(now), export_lines(now)
        names = max(cell_len(name) for name in [row[0] for row in rows] + [name for name, _value in lines]) + 2
        files = max((cell_len(row[2]) for row in rows), default=0)
        sizes = max((cell_len(row[3]) for row in rows), default=0)
        width = (self.app.size.width or 80) - 2 - names - files - sizes - 6
        for name, share, done, size in rows:
            text.append("\n" + set_cell_size(name, names), style="not bold #888888")
            if share is not None and with_bars and width >= 8:
                full = round(width * share)
                text.append(("#" if ascii_only else "█") * full,
                            style=f"not bold {_green(self.app) if share >= 1 else _blue(self.app)}")
                text.append(("." if ascii_only else "░") * (width - full) + "  ", style="not bold #555555")
            text.append(" " * (files - cell_len(done)) + done + "  " + " " * (sizes - cell_len(size)) + size,
                        style="not bold #ffffff")
        for name, value in lines:
            text.append("\n" + set_cell_size(name, names), style="not bold #888888")
            text.append(_plain(self.app, value), style="not bold #ffffff")
        return text

    def _bar(self, device) -> Text:
        """The card: its name, whether it is there, and how full it is."""
        from workbench_devices import gigabytes, online_text, spaces

        ascii_only = getattr(self.app, "ascii", False)
        text = Text(device.place.text() if device.place is not None else "", style="bold")
        text.append("  " + online_text(device, ascii_only),
                    style=f"not bold {_green(self.app)}" if device.here else "not bold #888888")
        text.append("  " + device.target, style="not bold #888888")
        if not device.online or not device.total:
            return text
        text.append("  " + gigabytes(device.total), style="not bold #aaaaaa")
        full, after = spaces(device, self._now_here())  # and the same after the next export (Merkliste 285)
        self._space(text, full)
        if after is not None:
            text.append("\n" + tr("devices.after"), style="bold")
            self._space(text, after, (self.app.size.height or 24) >= 34)  # a low terminal: only the numbers
        return text

    def _space(self, text: Text, device, with_bar: bool = True) -> None:
        """How full the drive is, with what the colors mean."""
        from workbench_devices import bar, legend

        ascii_only = getattr(self.app, "ascii", False)
        width = max((self.app.size.width or 80) - 4, 10)
        own, others = bar(device)
        first = round(width * own) or (1 if device.own else 0)
        second = min(round(width * others), width - first)
        signs = ("#", "=", ".") if ascii_only else ("█", "█", "░")
        colors = (_blue(self.app), "#888888", "#555555")
        if with_bar:
            text.append("\n")
            for sign, number, color in zip(signs, (first, second, width - first - second), colors):
                text.append(sign * number, style=f"not bold {color}")
        text.append("\n" if with_bar else "  ")
        for sign, part, color in zip(signs, legend(device), (colors[0], "#aaaaaa", "#ffffff")):
            text.append(f"{sign} {part}   ", style=f"not bold {color}")

    # What the keys do ------------------------------------------------------------------------------

    def _free(self) -> bool:
        return not self.busy and not self.app.deleting

    def action_next_device(self) -> None:
        """p: the next device."""
        if self.profiles and self._free():
            profile = self.profile
            self._highlight(self.profiles[(self.profiles.index(profile) + 1) % len(self.profiles)
                                          if profile is not None else 0].name)

    def _highlight(self, name: str) -> None:
        table = self.query_one("#golden-table", DataTable)
        key = "device:" + name
        if key in {row.value for row in table.rows}:
            table.move_cursor(row=table.get_row_index(key))

    def action_check_again(self) -> None:
        if self._free():
            self.now = None
            self.check()

    def action_golden(self) -> None:
        if self._free():
            self.app.show_golden(self)

    def action_take(self) -> None:
        """x and k are for the games of a device."""
        self.app.notify(tr("devices.take_hint"), timeout=4)

    def action_more(self) -> None:
        if not self._free():
            return
        there = [] if self.profile is None else [
            (tr("devices.games"), "Enter", self.action_open), (tr("devices.check"), "r", self.action_check_again),
            (tr("way.open_folder"), "o", self.action_open_folder),
            (tr("profile.delete"), tr("way.key_delete"), self.action_delete_profile)]
        self.app.menu([*there, (tr("keys.short.cleanup_all"), "F12", self.action_sync)])

    def action_new_profile(self) -> None:
        if self._free():
            self.app.push_form(ProfileScreen(self.root_folder, None, list(self.rows)), self._profile_saved)

    def _chosen_profile(self):
        """The device a key is for, or None and a word about it."""
        if not self._free():
            return None
        if self.profile is None:
            self.app.notify(tr("profile.none_chosen"), timeout=4)
        return self.profile

    def action_edit_profile(self) -> None:
        profile = self._chosen_profile()
        if profile is not None:
            self.app.push_form(ProfileScreen(self.root_folder, profile, list(self.rows)), self._profile_saved)

    def _profile_saved(self, name) -> None:
        if name is not None:
            self.query_one("#platform-filter", Input).value = self.app._devices_pattern = ""
            self._reload(name)
            self.app.notify(tr("profile.saved", name=name), timeout=4)

    def _reload(self, name: str | None) -> None:
        from workbench_profiles import load_profiles

        self.profiles, self.now = load_profiles(self.root_folder), None
        self.check(name or "")
        self.fill()
        if name is not None:
            self._highlight(name)

    def action_delete_profile(self) -> None:
        from workbench_profiles import delete_profile

        profile = self._chosen_profile()
        if profile is None:
            return

        def answered(yes) -> None:
            if yes:
                delete_profile(self.root_folder, profile.name)
                self._reload(None)
                self.app.notify(tr("profile.deleted", name=profile.name), timeout=4)

        self.app.ask("question", tr("profile.delete"), tr("profile.delete_question", name=profile.name), YES_NO, False,
                     then=answered)

    def action_export(self) -> None:
        """b and the blue button: the golden copy to this device, after the question with what changes there."""
        from workbench_devices import place_text
        from workbench_golden import golden_built, golden_folder

        if not self.profiles:
            self.action_new_profile()
            return
        profile, device = self._chosen_profile(), self.device
        if profile is None:
            return
        if not golden_built(self.root_folder):
            self.show_status(tr("export.no_golden", golden=golden_folder(self.root_folder)))
        elif device is not None and device.online is False:
            self.show_status(tr("devices.offline_export", name=profile.name, place=place_text(device)))
        else:
            self.app.export_to(profile.backend, profile=profile)

    def action_close(self) -> None:
        if self.busy:
            return
        if self.pattern:  # first all devices again
            self.action_leave_filter(clear=True)
            return
        self.dismiss(None)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """A double click opens the device, as in the overview (Merkliste 221)."""
        event.stop()
        if self.is_active:
            self.action_open()

    def action_open(self) -> None:
        """Enter: the games of the device; on a game the search found, with the cursor on it."""
        from workbench_devices import device_page
        from workbench_export import backend_label

        if not self._free():
            return
        if self.filter_focused():
            self.action_leave_filter()
            return
        profile, device = self.profile, self.device
        if profile is None:
            return
        key = _cursor_key(self.query_one("#golden-table", DataTable))
        at = key.removeprefix(self._key(profile) + "/") if key != self._key(profile) else None

        def opened(page, error) -> None:
            if error is not None:
                self.app.show_message("error", tr("profile.label").rstrip(" :"), error)
                return
            self.app.open_games(page, self.golden, self.root_folder, at, back)

        def back(changed) -> None:  # a game chosen, locked or freed: compared again
            if changed:
                self.check(profile.name)

        banner = tr("profile.working", name=profile.name, target=backend_label(profile.backend))
        self._at_work(None, banner, lambda report: device_page(
            self.root_folder, profile, device,
            lambda line, done, total: report(f"{banner}   {line}", done, total)), opened)

    def action_open_folder(self) -> None:
        from workbench_golden import open_in_file_manager

        device = self.device
        if not self._free() or device is None or not device.online:
            return
        folder = Path(device.target)
        while not folder.is_dir() and folder.parent != folder:  # nothing exported there yet
            folder = folder.parent
        error = open_in_file_manager(folder)
        self.app.notify(tr("golden.view.open_failed", folder=folder, error=error) if error
                        else tr("golden.view.opened", folder=folder), timeout=4)


class DatScreen(Page):
    """No-Intro's lists (P1) over the overview, as in the window: read them, check the files, see the numbers."""

    BINDINGS = [Binding("escape,q,Q", "close", show=False)]
    BUTTONS = {"dat-choose": "choose", "dat-stop": "stop", "dat-check": "check", "dat-preview": "preview",
               "dat-remove": "remove", "dat-back": "close"}

    def __init__(self, root: Path, rows, check: bool = False):
        super().__init__()
        self.root_folder = root
        self.rows = {row.folder: row for row in rows}
        self.check_at_once = check
        self.stop_event = None  # set while something runs: the button stops it
        self.changed = False  # the overview behind reads its numbers anew

    def compose(self) -> ComposeResult:
        import workbench_dat

        yield from page_top(self.app, workbench_way.COLLECTION)
        with Horizontal(id="keys-head"):
            yield Static(Text(tr("dat.title"), style=f"bold {_green(self.app)}"), id="keys-title")
            yield Static(tr("dat.tui_hint"), id="keys-hint", markup=False)
        yield Static(_plain(self.app, tr("dat.intro", address=workbench_dat.ADDRESS)), id="dat-intro", markup=False)
        yield Checkbox(tr("dat.rule"), workbench_dat.is_rule_on(self.root_folder), id="dat-rule", compact=True)
        yield Static(_plain(self.app, tr("dat.rule_hint")), id="dat-rule-hint", markup=False)
        with Horizontal(id="golden-buttons"):
            for ident, key in (("dat-choose", "dat.choose"), ("dat-stop", "dat.stop"), ("dat-check", "dat.check"),
                               ("dat-preview", "dat.preview"), ("dat-remove", "dat.remove"), ("dat-back", "dat.back")):
                yield Button(tr(key), id=ident, compact=True)
        yield Table(id="golden-table", cursor_type="row", zebra_stripes=False)
        yield Static("", id="status", markup=False)

    def on_mount(self) -> None:
        self.fill()
        self.query_one("#golden-table", DataTable).focus()
        self._set_busy(None)
        if self.check_at_once:
            self.call_after_refresh(self.action_check)

    def on_resize(self, _event) -> None:
        self.call_after_refresh(self._wrap_buttons)

    def _wrap_buttons(self) -> None:
        OverviewScreen.wrap(self.query("#golden-buttons"))

    def fill(self) -> None:
        import workbench_dat

        table = self.query_one("#golden-table", DataTable)
        chosen = _cursor_key(table)
        table.clear(columns=True)
        for column in ("platform", *workbench_dat.COLUMNS):
            mark = ("v " if self.app.ascii else "✓ ") if column == "verified" else ""
            table.add_column(mark + tr(f"dat.column.{column}"), key=column)
        for row in self.rows.values():
            style = "" if row.lists else "#888888"
            cells = [_padded(text, justify="right") if column in workbench_dat.NUMBERS else _padded(text, style=style)
                     for column, text in zip(workbench_dat.COLUMNS, workbench_dat.cells(row, _count))]
            table.add_row(_padded(row.name, style=style), *cells, key=row.folder)
        if chosen in self.rows:
            table.move_cursor(row=table.get_row_index(chosen))

    def selected(self):
        return self.rows.get(_cursor_key(self.query_one("#golden-table", DataTable)))

    def has_lists(self) -> bool:
        return any(row.lists for row in self.rows.values())

    def _set_busy(self, stop) -> None:
        self.stop_event = stop
        self.app.deleting = stop is not None  # nothing closes the program or changes the collection meanwhile
        for ident in self.BUTTONS:
            button = self.query_one(f"#{ident}", Button)
            if ident == "dat-stop":
                button.display, button.disabled = stop is not None, False
            else:
                button.disabled = stop is not None or (ident == "dat-preview" and not self.has_lists())
        self.query_one("#dat-rule", Checkbox).disabled = stop is not None
        self.query_one("#dat-check", Button).display = stop is None  # Stop stands in its place
        self.call_after_refresh(self._wrap_buttons)

    def _status(self, text: str) -> None:
        if self.is_attached:
            status = self.query_one("#status", Static)
            status.set_class(self.stop_event is not None, "working")
            status.update(_plain(self.app, text))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = self.BUTTONS.get(event.button.id)
        if action is not None:
            event.stop()
            getattr(self, f"action_{action}")()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        import workbench_dat

        event.stop()
        workbench_dat.set_rule(self.root_folder, event.value)
        self.changed = True

    def action_preview(self) -> None:
        """What the lists change in the choice, before F12."""
        import workbench_dat

        if self.stop_event is None and self.has_lists():
            self._run(lambda stop: workbench_dat.preview_work(self.root_folder, self.app.config_loader, stop),
                      lambda found: self.show_preview(found) if not self.stopped else None, tr("dat.preview_wait"),
                      changes=False)

    def show_preview(self, found) -> None:
        self.app.push_screen(DatPreviewScreen(found, self.query_one("#dat-rule", Checkbox).value))

    def _run(self, work, finished, banner: str, changes: bool = True) -> None:
        """work(stop) gives what runs in a thread; afterwards the numbers are read anew. changes: it may change
        those of the overview too."""
        import workbench_dat

        app, stop, last = self.app, threading.Event(), 0.0
        self.changed = self.changed or changes
        self._set_busy(stop)
        self._status(banner)
        self.set_focus(self.query_one("#dat-stop", Button))

        def report(text: str, done: int, total: int) -> None:
            nonlocal last
            now = time.monotonic()
            if now - last >= DELETE_REDRAW and not stop.is_set():
                last = now
                app.call_from_thread(self._status, text)

        def run() -> None:
            result, error, rows = None, None, None
            try:
                result = work(stop)(report)
            except Exception as problem:  # noqa: BLE001 - the page must not stay locked, whatever happens
                error = str(problem) or type(problem).__name__
            try:
                rows = workbench_dat.platform_counts(self.root_folder)
            except Exception as problem:  # noqa: BLE001
                error = error or str(problem) or type(problem).__name__
            app.call_from_thread(done, result, error, rows)

        def done(result, error, rows) -> None:
            self.stopped = stop.is_set()
            if rows is not None:
                self.rows = {row.folder: row for row in rows}
                self.fill()
            self._set_busy(None)
            self._status("")
            self.set_focus(self.query_one("#golden-table", DataTable))
            if error is not None:
                app.show_message("error", tr("dat.title"), error)
            else:
                finished(result)

        app.run_worker(run, thread=True, group="dat", exit_on_error=False)

    def action_stop(self) -> None:
        if self.stop_event is not None:
            self.stop_event.set()
            self.query_one("#dat-stop", Button).disabled = True
            self._status(tr("dat.stopping"))

    def action_close(self) -> None:
        if self.stop_event is None:
            self.dismiss(None)
            if self.changed:
                self.app.read_overview_behind()

    def action_choose(self) -> None:
        import workbench_dat

        if self.stop_event is None:
            self.app.push_screen(FolderScreen(workbench_dat.first_folder(), files=workbench_dat.FILES),
                                 lambda path: self.read(Path(path)) if path is not None else None)

    def read(self, path: Path, older: bool = False) -> None:
        import workbench_dat

        title = tr("dat.title")

        def go_on(outcome, text: str) -> None:
            if outcome.taken and not outcome.stopped and self.has_lists():
                self.action_check(text)
            elif text:
                self.app.show_message("info", title, text)

        def finished(outcome) -> None:
            text = outcome.message()
            if outcome.older and not outcome.stopped:
                self.app.ask("question", title, text + "\n\n" + tr("dat.import_older"),
                             then=lambda yes: self.read(path, older=True) if yes else go_on(outcome, ""))
            else:
                go_on(outcome, text)

        self._run(lambda stop: workbench_dat.import_work(self.root_folder, path, stop, older), finished,
                  tr("dat.reading"))

    def action_check(self, before: str = "") -> None:
        """Asks, then checks what has no result yet: all platforms or the highlighted one."""
        import workbench_dat

        if self.stop_event is not None:
            return
        title = tr("dat.title")
        if not self.has_lists():
            self.app.show_message("info", title, tr("dat.no_lists" if self.rows else "dat.no_platforms"))
            return
        plan = workbench_dat.check_plan(self.root_folder)
        row = self.selected()
        text, buttons = workbench_dat.check_question(plan, row, before)
        if not buttons:
            self.app.show_message("info", title, text)
            return

        def checked(outcome) -> None:
            if outcome.preview:
                self.app.ask("info", title, outcome.message(), (("dat.preview", True), ("dialog.ok", None)), None,
                             lambda shown: self.show_preview(outcome.preview) if shown else None)
            else:
                self.app.show_message("info", title, outcome.message())

        def answered(answer) -> None:
            if answer is not None:
                chosen = workbench_dat.chosen_plan(plan, row, answer)
                self._run(lambda stop: workbench_dat.check_work(chosen, stop, self.app.config_loader), checked,
                          tr("dat.patience"))

        self.app.ask("question", title, text, buttons, "all" if plan.tasks else None, answered)

    def action_remove(self) -> None:
        import workbench_dat

        row = self.selected()
        if self.stop_event is not None or row is None or not row.lists:
            return

        def answered(answer) -> None:
            if answer is not None:
                workbench_dat.remove_lists(self.root_folder, row.lists if answer == "one" else None)
                self.changed = True
                self.rows = {row.folder: row for row in workbench_dat.platform_counts(self.root_folder)}
                self.fill()
                self._set_busy(None)

        self.app.ask("warning", tr("dat.title"), tr("dat.remove_question", names=", ".join(row.lists)),
                     (("dat.remove_one", "one"), ("dat.remove_all", "all"), ("settings.cancel", None)), None, answered)


class DatPreviewScreen(Page):
    """What the lists change in the choice (P1), as in the window: per game what goes and what stays."""

    BINDINGS = [Binding("escape,q,Q", "close", show=False)]

    def __init__(self, found, on: bool):
        import workbench_dat

        super().__init__()
        self.rows = workbench_dat.preview_rows(found)
        self.text = workbench_dat.preview_text(found, on)

    def compose(self) -> ComposeResult:
        yield from page_top(self.app, workbench_way.COLLECTION)
        with Horizontal(id="keys-head"):
            yield Static(Text(tr("dat.preview_title"), style=f"bold {_green(self.app)}"), id="keys-title")
            yield Static(tr("dat.tui_hint"), id="keys-hint", markup=False)
        yield Static(_plain(self.app, self.text), id="dat-intro", markup=False)
        yield Table(id="golden-table", cursor_type="row", zebra_stripes=False)
        yield Static("", id="dat-detail", markup=False)

    def on_mount(self) -> None:
        table = self.query_one("#golden-table", DataTable)
        for key in ("dat.column.platform", "dat.preview_game", "dat.preview_goes", "dat.preview_stays"):
            table.add_column(tr(key))
        for index, row in enumerate(self.rows):
            table.add_row(*map(_padded, row), key=str(index))
        table.focus()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """The names are long: those of the highlighted game in full below the table."""
        if event.row_key.value is not None:
            _platform, _game, goes, stays = self.rows[int(event.row_key.value)]
            self.query_one("#dat-detail", Static).update(_plain(
                self.app, f"{tr('dat.preview_goes')}: {goes}\n{tr('dat.preview_stays')}: {stays}"))

    def action_close(self) -> None:
        self.dismiss(None)


class ProfileScreen(FormPage):
    """A device's form (+ or e on the page Devices): name, system, stars, size and folders; the other rules and what
    is transferred open below their buttons, beside which stands what is chosen (Merkliste 218). Ctrl+S saves (the
    screen returns the name), Esc goes back unsaved (None)."""

    GROUPS = ("more", "transfer")

    BINDINGS = [Binding("ctrl+s", "save", show=False, priority=True), Binding("escape", "cancel", show=False)]

    UNSAVED_TEXT = "profile.unsaved"

    def station(self) -> str:
        return workbench_way.DEVICES

    def changed(self) -> bool:
        return self.state() != self.saved

    def __init__(self, root, profile, folders: list[str]):
        super().__init__()
        self.root_folder = root
        self.profile = profile
        self.folders = folders

    def compose(self) -> ComposeResult:
        from textual.widgets import Checkbox, SelectionList
        from workbench_genres import genre_name
        from workbench_export import backend_label
        from workbench_platforms import BACKENDS, media_root
        from workbench_profiles import genre_items, one_picture

        profile = self.profile
        backend = profile.backend if profile is not None and profile.backend in BACKENDS else BACKENDS[0]
        title = tr("profile.form_edit", name=profile.name) if profile is not None else tr("profile.form_new")
        size = profile.max_bytes / 1024 ** 3 if profile is not None and profile.max_bytes else None
        yield from page_top(self.app, self.station())
        with Horizontal(id="keys-head"):
            yield Static(Text(title, style=f"bold {_blue(self.app)}"), id="keys-title")
        yield Static(tr("game.edit.tui_hint"), id="profile-keys", markup=False)
        # Merkliste 104: each label in one line with its field, at one width; what a field means when empty
        # stands grey behind a short field or inside a long one; the groups apart by an empty line.
        labels = {key: split_hint(tr(key, default=default)) for key, default in (
            ("profile.field.name", ""), ("profile.field.backend", ""), ("profile.field.years", ""),
            ("profile.field.size", ""), ("profile.field.stars", ""), ("profile.field.metadata", ""),
            ("profile.field.transfer", ""), ("profile.field.doubles", ""),
            ("profile.field.checked", ""), ("profile.field.composed", ""),
            ("profile.field.games_dir", "Targets/…/ROMs"), ("profile.field.esde_dir", f"Targets/…/{media_root(backend)}"))}
        from rich.cells import cell_len

        width = min(max(cell_len(label) for label, _hint in labels.values()) + 2, 34)  # longer ones wrap

        def label(key: str) -> Static:
            widget = Static(labels[key][0], classes="profile-label", markup=False)
            widget.styles.width = width
            return widget

        def hint(key: str) -> Static:
            return Static(labels[key][1], classes="profile-hint", markup=False)

        with VerticalScroll(id="profile-body"):
            with Horizontal(classes="edit-row"):
                yield label("profile.field.name")
                yield Input(profile.name if profile is not None else "", id="profile-name", select_on_focus=False,
                            placeholder=labels["profile.field.name"][1], compact=True)
            with Horizontal(classes="edit-row"):
                yield label("profile.field.backend")
                yield Select([(backend_label(name), name) for name in BACKENDS], value=backend, allow_blank=False,
                             id="profile-backend", compact=True)
            with Horizontal(classes="edit-row profile-group"):
                yield label("profile.field.stars")
                yield Input(f"{profile.min_stars:g}" if profile is not None and profile.min_stars else "",
                            id="profile-stars", classes="profile-short profile-stars", compact=True,
                            placeholder=tr("profile.placeholder.stars"))
                yield hint("profile.field.stars")
            with Horizontal(classes="edit-row"):
                yield label("profile.field.size")
                yield Input(f"{size:g}" if size else "", id="profile-size", classes="profile-short profile-size",
                            compact=True, placeholder=tr("profile.placeholder.size"))
                yield hint("profile.field.size")
            # Where the export goes (Merkliste 35): empty for Targets; typed, or chosen with the program's own folder
            # choice behind the field (Merkliste 112)
            for key, ident, value in (
                    ("profile.field.games_dir", "profile-games-dir", profile.games_dir if profile else None),
                    ("profile.field.esde_dir", "profile-esde-dir", profile.esde_dir if profile else None)):
                with Horizontal(classes="edit-row"):
                    yield label(key)
                    yield Input(value or "", id=ident, placeholder=labels[key][1], compact=True)
                    yield Button(tr("profile.choose_folder"), id=f"{ident}-choose", classes="profile-choose",
                                 compact=True)
            with Horizontal(classes="edit-row profile-group"):
                yield Button("", id="profile-open-more", classes="profile-open", compact=True)
                yield Static("", id="profile-chosen-more", classes="profile-hint", markup=False)
            with Vertical(id="profile-group-more", classes="profile-fields"):
                with Horizontal(classes="edit-row"):
                    yield label("profile.field.years")
                    yield Input(str(profile.year_from) if profile is not None and profile.year_from else "",
                                id="profile-year-from", classes="profile-short profile-year", compact=True,
                                placeholder=tr("profile.placeholder.year_from"))
                    yield Static("–", classes="profile-dash")
                    yield Input(str(profile.year_to) if profile is not None and profile.year_to else "",
                                id="profile-year-to", classes="profile-short profile-year", compact=True,
                                placeholder=tr("profile.placeholder.year_to"))
                    yield hint("profile.field.years")
                with Horizontal(classes="edit-row"):
                    from workbench_profiles import PROFILE_METADATA

                    yield label("profile.field.metadata")
                    with Container(id="profile-metadata-grid"):  # three columns, so that a narrow terminal shows all
                        for name in PROFILE_METADATA:
                            yield Checkbox(tr(f"profile.metadata.{name}"),
                                           profile is not None and name in profile.metadata,
                                           id=f"profile-metadata-{name}", classes="profile-metadata", compact=True)
                    yield hint("profile.field.metadata")
                with Horizontal(classes="edit-row"):  # a game there several times: all, the larger, the smaller (155)
                    from workbench_profiles import CHECKED, DOUBLES

                    yield label("profile.field.doubles")
                    yield Select([(tr(f"profile.doubles.{name}"), name) for name in ("both", *DOUBLES)],
                                 value=(profile.doubles if profile is not None else None) or "both", allow_blank=False,
                                 id="profile-doubles", compact=True)
                with Horizontal(classes="edit-row"):  # what the lists of known games say (P1)
                    yield label("profile.field.checked")
                    yield Select([(tr(f"profile.checked.{name}"), name) for name in ("all", *CHECKED)],
                                 value=(profile.checked if profile is not None else None) or "all", allow_blank=False,
                                 id="profile-checked", compact=True)
                # Merkliste 34: each list as wide as its longest entry, side by side on the left
                heading = tr("profile.field.platforms")
                names = [genre_name(number) + ("  " if main else "") for number, main in genre_items()]
                with Horizontal(id="profile-lists"):
                    with Vertical(id="profile-platforms-box") as box:
                        box.styles.width = max([len(name) for name in self.folders] + [len(heading) - 8, 16]) + 8
                        yield Static(heading, classes="profile-list-label", markup=False)
                        platforms = {name.casefold() for name in (profile.platforms if profile is not None else [])}
                        yield SelectionList(*((name, name, name.casefold() in platforms) for name in self.folders),
                                            id="profile-platforms", compact=True)
                    with Vertical(id="profile-genres-box") as box:
                        box.styles.width = max(len(name) for name in names) + 8
                        yield Static(tr("profile.field.genres"), classes="profile-list-label", markup=False)
                        genres = set(profile.genres if profile is not None else [])
                        yield SelectionList(*(((genre_name(number) if main is None else "  " + genre_name(number)),
                                               number, number in genres) for number, main in genre_items()),
                                            id="profile-genres", compact=True)
            with Horizontal(classes="edit-row profile-group"):
                yield Button("", id="profile-open-transfer", classes="profile-open", compact=True)
                yield Static("", id="profile-chosen-transfer", classes="profile-hint", markup=False)
            with Vertical(id="profile-group-transfer", classes="profile-fields"):
                with Horizontal(classes="edit-row"):  # what goes to the target where a game has it (164)
                    from workbench_profiles import TRANSFERS

                    yield label("profile.field.transfer")
                    with Container(id="profile-transfer-grid"):
                        for name in TRANSFERS:
                            yield Checkbox(tr(f"profile.transfer.{name}"), profile is None or name not in profile.leave_out,
                                           id=f"profile-transfer-{name}", classes="profile-metadata", compact=True)
                    yield hint("profile.field.transfer")
                with Horizontal(classes="edit-row", id="profile-composed-row") as row:  # one picture (323)
                    row.display = one_picture(backend)
                    yield label("profile.field.composed")
                    yield Checkbox(tr("profile.composed"), profile is None or profile.composed,
                                   id="profile-composed", compact=True)
            with Horizontal(id="edit-buttons"):
                yield Button(tr("profile.save"), id="profile-save", compact=True)
                yield Button(tr("settings.cancel"), id="profile-cancel", compact=True)

    def on_mount(self) -> None:
        self.query_one("#profile-name", Input).focus()
        for group in self.GROUPS:
            self.query_one(f"#profile-group-{group}").display = False
        self._show_groups()
        self.saved = self.state()  # as the profile is stored: Esc and Cancel ask if it was changed (Merkliste 151)
        self.call_after_refresh(self._align_lists)

    def _show_groups(self) -> None:
        """Beside the two buttons what is chosen below them, so that nothing has to be opened to see it."""
        from workbench_devices import form_text

        try:
            profile = self._profile("-")  # it has no name yet, perhaps
        except ValueError:  # half a number is typed
            return
        arrows = ("v", ">") if getattr(self.app, "ascii", False) else ("▼", "▶")
        for group in self.GROUPS:
            is_open = self.query_one(f"#profile-group-{group}").display
            self.query_one(f"#profile-open-{group}", Button).label = Text(
                f'{arrows[0] if is_open else arrows[1]} {tr(f"devices.form.{group}")}')
            self.query_one(f"#profile-chosen-{group}", Static).update(_plain(self.app, form_text(profile, group)))

    def on_checkbox_changed(self, _event) -> None:
        self._show_groups()

    def on_selection_list_selected_changed(self, _event) -> None:
        self._show_groups()

    def on_input_changed(self, _event) -> None:
        self._show_groups()

    def state(self) -> tuple:
        """All fields as they stand."""
        from textual.widgets import SelectionList
        from workbench_profiles import PROFILE_METADATA, TRANSFERS

        fields = ("name", "year-from", "year-to", "size", "stars", "games-dir", "esde-dir")
        return (*(self.query_one(f"#profile-{name}", Input).value for name in fields),
                self.query_one("#profile-backend", Select).value, self.query_one("#profile-doubles", Select).value,
                self.query_one("#profile-checked", Select).value,
                *(self.query_one(f"#profile-metadata-{name}").value for name in PROFILE_METADATA),
                *(self.query_one(f"#profile-transfer-{name}").value for name in TRANSFERS),
                self.query_one("#profile-composed").value,
                *(frozenset(self.query_one(f"#profile-{name}", SelectionList).selected)
                  for name in ("platforms", "genres")))

    def on_resize(self) -> None:
        self.call_after_refresh(self._align_lists)

    def _align_lists(self) -> None:
        """Both lists begin in the same row (Merkliste 110): the headings get the height of the higher one, which
        wraps in a narrow column (the genres' hint)."""
        headings = list(self.query(".profile-list-label").results(Static))
        if len(headings) < 2:
            return
        for heading in headings:
            heading.styles.height = "auto"
        self.refresh(layout=True)
        self.call_after_refresh(self._match_heights, headings)

    def _match_heights(self, headings) -> None:
        height = max(heading.size.height for heading in headings)
        if height > 0:
            for heading in headings:
                heading.styles.height = height

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "profile-save":
            self.action_save()
        elif event.button.id == "profile-cancel":
            self.action_cancel()
        elif event.button.id in ("profile-open-more", "profile-open-transfer"):
            group = self.query_one("#profile-group-" + event.button.id.removeprefix("profile-open-"))
            group.display = not group.display
            self._show_groups()
            self.call_after_refresh(self._align_lists)
            self.call_after_refresh(event.button.scroll_visible, top=group.display)
        elif event.button.id in ("profile-games-dir-choose", "profile-esde-dir-choose"):
            self.choose_folder(event.button.id.removesuffix("-choose"))

    def on_select_changed(self, event: Select.Changed) -> None:
        """Another device: the folder an empty field stands for is another for muOS (Merkliste 193)."""
        self._show_groups()
        if event.select.id == "profile-backend":
            from workbench_platforms import media_root
            from workbench_profiles import one_picture

            self.query_one("#profile-composed-row").display = one_picture(event.value)
            self.query_one("#profile-esde-dir", Input).placeholder = split_hint(
                tr("profile.field.esde_dir", default=f"Targets/…/{media_root(event.value)}"))[1]

    def choose_folder(self, ident: str) -> None:
        """The program's own folder choice for a target folder (Merkliste 112); it starts at the typed folder, or
        the nearest one of it that exists. The chosen folder goes into the field; Esc leaves it as it was."""
        field = self.query_one(f"#{ident}", Input)
        text = field.value.strip().strip('"')
        start = Path(text) if text else None
        while start is not None and not start.is_dir():
            start = start.parent if start.parent != start else None

        def chosen(folder) -> None:
            if folder is not None:
                field.value = str(folder)
            field.focus()

        self.app.push_screen(FolderScreen(start), chosen)

    def _profile(self, name: str | None = None):
        """The profile as filled in; ValueError with a message for the user if a value is wrong."""
        from textual.widgets import SelectionList
        from workbench_profiles import PROFILE_METADATA, TRANSFERS, profile_from_form

        return profile_from_form(
            name or self.query_one("#profile-name", Input).value, self.query_one("#profile-backend", Select).value,
            self.query_one("#profile-platforms", SelectionList).selected,
            self.query_one("#profile-year-from", Input).value, self.query_one("#profile-year-to", Input).value,
            self.query_one("#profile-size", Input).value, self.query_one("#profile-genres", SelectionList).selected,
            [name for name in PROFILE_METADATA if self.query_one(f"#profile-metadata-{name}").value],
            self.query_one("#profile-stars", Input).value, self.query_one("#profile-games-dir", Input).value,
            self.query_one("#profile-esde-dir", Input).value, self.query_one("#profile-doubles", Select).value,
            [name for name in TRANSFERS if self.query_one(f"#profile-transfer-{name}").value],
            self.query_one("#profile-checked", Select).value, self.query_one("#profile-composed").value)

    def action_save(self) -> None:
        from workbench_profiles import save_profile

        try:
            profile = self._profile()
            save_profile(self.root_folder, profile, old_name=self.profile.name if self.profile is not None else None)
        except (OSError, ValueError) as error:
            self.app.show_message("error", tr("profile.label").rstrip(": "), str(error))
            return
        self.dismiss(profile.name)

    def action_cancel(self) -> None:
        if self.state() == self.saved:
            self.dismiss(None)
            return

        def answered(answer) -> None:
            if answer == "save":
                self.action_save()
            elif answer == "discard":
                self.dismiss(None)

        self.app.ask("question", tr("profile.unsaved_title"), tr("profile.unsaved"),
                     [("profile.save", "save"), ("profile.discard", "discard"), ("profile.keep_editing", None)],
                     "save", answered)


class EditScreen(FormPage):
    """The form for a game's information (e in the game view): Ctrl+S saves, Esc goes back unsaved."""

    BINDINGS = [Binding("ctrl+s", "save", show=False, priority=True), Binding("escape", "cancel", show=False)]

    def __init__(self, name: str, info: dict | None, on_save=None):
        super().__init__()
        self.file_name = name
        self.info = info
        self.on_save = on_save  # a game of the golden copy (Merkliste 32): saved there, not by the list

    def compose(self) -> ComposeResult:
        from workbench_view import EDIT_FIELDS, edit_label, form_values

        values = form_values(self.info)
        green = _green(self.app) if self.on_save is None else (
            "#ffff55" if getattr(self.app, "colors16", False) else "#e3b341")  # the golden copy in yellow
        yield from page_top(self.app, self.station())
        with Horizontal(id="keys-head"):
            yield Static(Text(tr("game.edit.title", name=self.file_name), style=f"bold {green}"), id="keys-title")
            yield Static(tr("game.edit.tui_hint"), id="keys-hint", markup=False)
        with VerticalScroll(id="edit-body"):
            for column, kind in EDIT_FIELDS:
                if kind == "flag":
                    switch = DotSwitch(edit_label(column), values[column], id=f"edit-{column}", compact=True)
                    yield _plain_radio(switch) if getattr(self.app, "ascii", False) else switch
                    continue
                if kind == "genre":  # Recalbox's genres; the number is stored
                    from workbench_genres import choices

                    with Horizontal(classes="edit-row"):
                        yield Static(edit_label(column), classes="edit-label", markup=False)
                        options = [(label, number) for number, label in choices()]
                        known = values[column] in {number for _label, number in options}
                        yield Select(options, value=values[column] if known else Select.NULL, allow_blank=True,
                                     prompt=tr("game.edit.no_genre"), id=f"edit-{column}", compact=True)
                    continue
                # Label and field on one line, compact, so that the whole form fits in 80 x 24.
                with Horizontal(classes="edit-row"):
                    yield Static(edit_label(column), classes="edit-label", markup=False)
                    if kind == "multiline":
                        yield TextArea(values[column], id=f"edit-{column}", soft_wrap=True, show_line_numbers=False,
                                       compact=True)
                    else:
                        # Not selected on focus: a typed letter must not replace the whole name.
                        yield Input(values[column], id=f"edit-{column}", select_on_focus=False, compact=True)
            with Horizontal(id="edit-buttons"):
                yield Button(tr("settings.save"), id="edit-save", compact=True)
                yield Button(tr("settings.cancel"), id="edit-cancel", compact=True)

    def on_mount(self) -> None:
        self.query_one("#edit-name", Input).focus()
        self.before = self.values()

    def changed(self) -> bool:
        return self.values() != self.before

    def values(self) -> dict:
        from workbench_view import EDIT_FIELDS

        result = {}
        for column, kind in EDIT_FIELDS:
            widget = self.query_one(f"#edit-{column}")
            if isinstance(widget, Select):
                result[column] = None if widget.value in (Select.NULL, Select.BLANK) else widget.value
            else:
                result[column] = widget.text if isinstance(widget, TextArea) else widget.value
        return result

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "edit-save":
            self.action_save()
        elif event.button.id == "edit-cancel":
            self.action_cancel()

    def action_save(self) -> None:
        if self.on_save is not None:
            self.on_save(self)
            return
        self.app.save_edit(self)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ScreenScraperScreen(FormPage):
    """The account at ScreenScraper, what it may fill and the language of the descriptions, as in the window
    (Merkliste 163). Ctrl+S saves, Esc goes back; True if it was saved."""

    SAVES = False  # after saving the scraping goes on: that is no way to another page
    UNSAVED = False

    BINDINGS = [Binding("ctrl+s", "save", show=False, priority=True), Binding("escape", "cancel", show=False)]

    def __init__(self, note: str | None = None):
        super().__init__()
        self.note = note

    def compose(self) -> ComposeResult:
        from workbench_scrape import FIELDS, MEDIA
        from workbench_picture import can_look, there
        from workbench_scrape_run import load_account, load_check, load_choice, shown_name

        self.saved = load_account(self.app.settings_path)
        wanted, language = load_choice(self.app.settings_path)
        green = _green(self.app)
        yield from page_top(self.app, self.station())
        with Horizontal(id="keys-head"):
            yield Static(Text("ScreenScraper", style=f"bold {green}"), id="keys-title")
            yield Static(tr("game.edit.tui_hint"), id="keys-hint", markup=False)
        with VerticalScroll(id="edit-body"):
            if self.note:
                yield Static(Text(self.note, style="#ffff55" if getattr(self.app, "colors16", False) else "#e3b341"),
                             classes="scraper-text")
            yield Static(Text(tr("scrape.account_heading"), style=f"bold {green}"), classes="scraper-text")
            for name, key, value in (("name", "scrape.user", self.saved.name if self.saved else ""),
                                     ("password", "scrape.password", "")):
                yield Static(tr(key), markup=False)
                yield Input(value, id=f"scraper-{name}", password=name == "password", select_on_focus=False,
                            compact=True)
            kept = tr("scrape.password_kept") + " " if self.saved else ""
            yield Static(kept + tr("scrape.password_place"), classes="scraper-text scraper-note", markup=False)
            with Horizontal(classes="scraper-row"):
                yield Button(tr("scrape.check"), id="scraper-check", compact=True)
                yield Static("", id="scraper-result", markup=False)
            yield Static(Text(tr("scrape.wanted"), style=f"bold {green}"), classes="scraper-text")
            with Container(id="scraper-wanted"):
                for name in (*FIELDS, *MEDIA):
                    box = DotSwitch(shown_name(name), name in wanted, id=f"scraper-want-{name}", compact=True)
                    yield _plain_radio(box) if getattr(self.app, "ascii", False) else box
            if there():
                box = DotSwitch(tr("scrape.check_pictures"), load_check(self.app.settings_path),
                                id="scraper-check-pictures", compact=True, disabled=not can_look())
                yield _plain_radio(box) if getattr(self.app, "ascii", False) else box
                yield Static(tr("scrape.check_note"), classes="scraper-text scraper-note", markup=False)
            yield Static(tr("scrape.language"), classes="scraper-text", markup=False)
            yield Select([(tr("scrape.language_program"), ""), *((name, code) for code, name in LANGUAGE_NAMES.items())],
                         value=language or "", allow_blank=False, id="scraper-language", compact=True)
            if self.app.collection_root is not None:
                yield Static(Text(tr("scrape.discard.heading"), style=f"bold {green}"), classes="scraper-text")
                with Horizontal(classes="scraper-row"):
                    yield Button(tr("scrape.discard.button"), id="scraper-discard", compact=True)
                    yield Static("", id="scraper-discarded", markup=False)
            with Horizontal(id="edit-buttons"):
                yield Button(tr("settings.save"), id="scraper-save", compact=True)
                yield Button(tr("settings.cancel"), id="scraper-cancel", compact=True)

    def on_mount(self) -> None:
        self.query_one("#scraper-name", Input).focus()
        self.before = self.state()

    def state(self) -> tuple:
        """All fields as they stand."""
        return (*(field.value for field in self.query(Input)), *(box.value for box in self.query(DotSwitch)),
                self.query_one("#scraper-language", Select).value)

    def changed(self) -> bool:
        return self.state() != self.before

    def account(self):
        """What the fields say; an empty password is the one saved, as long as the name is the same."""
        from workbench_screenscraper import Login

        name = self.query_one("#scraper-name", Input).value.strip()
        password = self.query_one("#scraper-password", Input).value
        if not password and self.saved is not None and name.casefold() == self.saved.name.casefold():
            password = self.saved.password
        return Login(name, password) if name and password else None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        {"scraper-save": self.action_save, "scraper-cancel": self.action_cancel, "scraper-check": self.check,
         "scraper-discard": self.discard}[event.button.id]()

    def _show(self, text: str, where: str = "#scraper-result") -> None:
        if self.is_attached:
            self.query_one(where, Static).update(text)

    def check(self) -> None:
        from workbench_scrape_run import developer_login, error_text, free_today
        from workbench_screenscraper import Client, ScreenScraperError

        account, developer = self.account(), developer_login()
        if account is None or developer is None:
            self._show(tr("scrape.incomplete" if account is None else "scrape.no_access"))
            return
        self._show(tr("scrape.connecting"))

        def work() -> None:
            try:
                limits = Client(developer, account, timeout=20).account()
                text = tr("scrape.checked")
                if limits.per_day is not None:
                    text += " " + tr("scrape.free", free=_count(free_today(limits)), limit=_count(limits.per_day))
            except ScreenScraperError as error:
                text = error_text(error.kind)
            self.app.call_from_thread(self._show, text)

        self.app.run_worker(work, thread=True, group="scraper", exit_on_error=False)

    def discard(self) -> None:
        """Everything that came from ScreenScraper goes again, after a question."""
        from workbench_scrape_run import discard_scraped, scraped_games

        root, where = self.app.collection_root, "#scraper-discarded"
        try:
            games = scraped_games(root)
        except (OSError, ValueError) as error:
            self._show(str(error), where)
            return
        if not games:
            self._show(tr("scrape.discard.nothing"), where)
            return

        def work() -> None:
            try:
                discard_scraped(root)
                text = tr("scrape.discard.done", count=_count(len(games)))
            except Exception as error:  # noqa: BLE001 - the page must not stay locked
                text = str(error) or type(error).__name__
            self.app.call_from_thread(done, text)

        def done(text: str) -> None:
            self.app.deleting = False
            self.app.scraped_discarded()
            self._show(text, where)

        def answered(yes) -> None:
            if yes:
                self.app.deleting = True
                self._show(tr("scrape.discard.running"), where)
                self.app.run_worker(work, thread=True, group="scraper", exit_on_error=False)

        self.app.ask("question", "ScreenScraper", tr("scrape.discard.question", count=_count(len(games))),
                     (("scrape.discard.yes", True), ("settings.cancel", False)), False, answered)

    def action_save(self) -> None:
        from workbench_scrape import FIELDS, MEDIA
        from workbench_scrape_run import save_account, save_choice

        if self.app.deleting:
            return
        account = self.account()
        if account is None and any(self.query_one(f"#scraper-{name}", Input).value.strip()
                                   for name in ("name", "password")):
            self._show(tr("scrape.incomplete"))
            return
        try:
            save_account(self.app.settings_path, account)  # both fields emptied: forgets the account
            save_choice(self.app.settings_path,
                        [name for name in (*FIELDS, *MEDIA) if self.query_one(f"#scraper-want-{name}").value],
                        self.query_one("#scraper-language", Select).value or None,
                        any(box.value for box in self.query("#scraper-check-pictures")))
        except OSError as error:
            self._show(str(error))
            return
        self.dismiss(True)

    def action_cancel(self) -> None:
        if not self.app.deleting:
            self.dismiss(False)


class ScreenScraperSearchScreen(FormPage):
    """Games of ScreenScraper by name, to pick the right one for a game, as in the window (Merkliste 163);
    dismiss() hands what was filled, None, or what ScreenScraper said when it refused the account."""

    BINDINGS = [Binding("escape", "cancel", show=False), Binding("ctrl+s", "take", show=False, priority=True)]

    def __init__(self, client, one, stop):
        super().__init__()
        self.client, self.one, self.stop = client, one, stop
        self.hits: list = []
        self.working = False

    def compose(self) -> ComposeResult:
        from workbench_scrape_run import search_text, shown_name

        title = tr("scrape.search.title", name=self.one.rom.rsplit("/", 1)[-1])
        yield from page_top(self.app, self.station())
        with Vertical(id="search-page"):
            with Horizontal(id="keys-head"):
                yield Static(Text(title, style=f"bold {_green(self.app)}"), id="keys-title")
            yield Static(tr("scrape.search.lacks", names=", ".join(map(shown_name, self.one.gaps))),
                         classes="scraper-text scraper-note", markup=False)
            with Horizontal(classes="scraper-row"):
                yield Input(search_text(self.one), id="search-text", select_on_focus=False, compact=True)
                yield Button(tr("scrape.search.search"), id="search-go", compact=True)
            yield Static("", id="search-result", markup=False)
            yield Table(id="search-hits", cursor_type="row", zebra_stripes=False)
            with VerticalScroll(id="search-about"):
                yield Static("", id="search-details", markup=False)
            with Horizontal(id="edit-buttons"):
                yield Button(tr("scrape.search.take"), id="search-take", compact=True)
                yield Button(tr("settings.cancel"), id="search-cancel", compact=True)

    def on_mount(self) -> None:
        table = self.query_one("#search-hits", DataTable)
        for key in ("game.field.name", "scrape.search.year", "game.field.publisher", "game.field.players"):
            table.add_column(tr(key))
        self._show_details()
        self.search()

    def _show(self, text: str) -> None:
        self.query_one("#search-result", Static).update(text)

    def _ask(self, text: str, work, done) -> None:
        """work() in a thread while text is shown; done(result) follows unless it failed or Esc stopped it."""
        from workbench_scrape_run import error_text
        from workbench_screenscraper import LOGIN, ScreenScraperError, Stopped

        if self.working:
            return
        self.working = True
        self.stop.clear()
        self._show(text)
        self._show_details()

        def run() -> None:
            result = problem = None
            try:
                result = work()
            except Stopped:
                problem = tr("scrape.search.stopped")
            except ScreenScraperError as error:
                problem = error_text(error.kind)
                if error.kind == LOGIN:
                    self.app.call_from_thread(self.dismiss, problem)
                    return
            except Exception as error:  # noqa: BLE001 - the page must not stay locked
                problem = str(error) or type(error).__name__
            self.app.call_from_thread(finished, result, problem)

        def finished(result, problem) -> None:
            self.working = False
            self.stop.clear()
            if not self.is_attached:
                return
            if problem is not None:
                self._show(problem)
                self._show_details()
            else:
                done(result)

        self.app.run_worker(run, thread=True, group="scraper", exit_on_error=False)

    def search(self) -> None:
        from workbench_scrape_run import search_games

        text = self.query_one("#search-text", Input).value.strip()
        if text:
            self._ask(tr("scrape.search.running"), lambda: search_games(self.client, self.one, text), self._found)

    def _found(self, hits) -> None:
        self.hits = hits
        table = self.query_one("#search-hits", DataTable)
        table.clear()
        for hit in hits:
            table.add_row(Text(hit.name), Text(hit.year), Text(hit.publisher), Text(hit.players))
        self._show(tr("scrape.search.found", count=len(hits)) if hits else tr("scrape.search.none"))
        self.set_focus(table if hits else self.query_one("#search-text", Input))
        self._show_details()

    def _hit(self):
        row = self.query_one("#search-hits", DataTable).cursor_row
        return self.hits[row] if 0 <= row < len(self.hits) else None

    def _show_details(self) -> None:
        from workbench_scrape_run import shown_name

        hit, lines = self._hit(), []
        gift = [*hit.gift.values, *hit.gift.media] if hit is not None else []
        self.query_one("#search-take", Button).disabled = self.working or not gift
        if hit is not None:
            lines.append(f"{tr('scrape.search.fills')} {', '.join(map(shown_name, gift))}" if gift
                         else tr("scrape.search.nothing"))
            if gift and hit.replaces:
                lines.append(tr("scrape.search.replaces"))
            if hit.about:
                lines += ["", hit.about]
        self.query_one("#search-details", Static).update("\n".join(lines))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        event.stop()
        self._show_details()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_take()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.search()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        {"search-go": self.search, "search-take": self.action_take, "search-cancel": self.action_cancel}[
            event.button.id]()

    def action_take(self) -> None:
        from workbench_scrape_run import take_hit

        hit = self._hit()
        if hit is None or not (hit.gift.values or hit.gift.media):
            return

        def taken(gift) -> None:
            if gift.values or gift.media:
                self.dismiss(gift)
            else:
                self._show(tr("scrape.search.nothing"))
                self._show_details()

        self._ask(tr("scrape.search.loading"), lambda: take_hit(self.client, self.one, hit), taken)

    def action_cancel(self) -> None:
        """Esc: stops the request under way, else goes back."""
        if self.working:
            self.stop.set()
        else:
            self.dismiss(None)


def _blue(app) -> str:
    """A folder of the golden copy that is not up to date; yellow is the color of its headings."""
    return "#5555ff" if getattr(app, "colors16", False) else "#58a6ff"


def _red(app) -> str:
    """The red of the discarded files."""
    return "#ff5555" if getattr(app, "colors16", False) else "#ff6b6b"


def _green(app) -> str:
    """The green of the kept files: in 16 colors the standard green."""
    return "#00aa00" if getattr(app, "colors16", False) else "#3fb950"


class ShortKeys(Static):
    """The few keys of a view, above the status: key in green, then what it does.

    A narrow terminal breaks the line only between entries, never inside one ("F1 / ?" stays whole).
    """

    def __init__(self, context: str, **kwargs):
        super().__init__("", **kwargs)
        self.context = context

    def show(self, context: str) -> None:
        self.context = context
        self.refresh(layout=True)

    def _entries(self) -> list[Text]:
        from workbench_keys import short_keys

        green = _green(self.app)
        return [Text.assemble((key, f"bold {green}"), " " + description)
                for key, description in short_keys(self.context)]

    def _lines(self, width: int) -> list[Text]:
        lines, line = [], Text()
        for entry in self._entries():
            if line.cell_len and line.cell_len + 3 + entry.cell_len > width:
                lines.append(line)
                line = Text()
            if line.cell_len:
                line.append("   ")
            line.append_text(entry)
        lines.append(line)
        return lines

    def render(self) -> Text:
        return Text("\n").join(self._lines(self.content_region.width or 10_000))

    def get_content_width(self, container, viewport) -> int:
        return self._lines(10_000)[0].cell_len

    def get_content_height(self, container, viewport, width: int) -> int:
        return len(self._lines(width))


class SettingsScreen(Page):
    """Language, region priority and low priority tags, in place of the list as in the window.

    It only edits; the app saves (WorkbenchApp.save_settings), as the window does. A broken file
    raises ValueError before anything opens, so that it is never overwritten.
    """

    BINDINGS = [
        Binding("escape", "cancel", show=False),
        # Priority: in a text field Ctrl+E would otherwise only move to the end (End does that too).
        Binding("ctrl+e", "cancel", show=False, priority=True),
        Binding("ctrl+s", "save", show=False, priority=True),
    ]

    def __init__(self, config_file, root_folder=None, platform=None):
        super().__init__()
        self.config_file = config_file
        from workbench_db import settings_for

        # A platform of a collection may have settings of its own (stored in the database).
        self.root_folder, self.platform = root_folder, platform
        self.values, self.own = settings_for(config_file, root_folder, platform)
        self.own_before = self.own
        self.regions = list(self.values["region_priority"])
        language = self.values["language"]
        self.language = language if language in LANGUAGE_NAMES else current_language()

    def compose(self) -> ComposeResult:
        with Horizontal(id="settings-head"):
            yield Static(tr("settings.title"), id="settings-title", markup=False)
            yield Button(tr("settings.save"), id="settings-save", compact=True)
            yield Button(tr("settings.cancel"), id="settings-cancel", compact=True)
        from workbench_db import settings_location

        # Where the settings are saved, in a line of its own: a long path must not be cut off.
        yield Static(settings_location(self.config_file, self.root_folder, self.own), id="settings-file", markup=False)
        if self.platform is not None:
            with Horizontal(id="scope-row"):
                yield Static(tr("settings.scope_label"), id="scope-label", markup=False)
                with RadioSet(id="scope"):
                    for value, text in ((False, tr("settings.scope_default")),
                                        (True, tr("settings.scope_own", platform=self.platform.upper()))):
                        button = RadioButton(text, value=value == self.own, id=f"scope-{'own' if value else 'default'}")
                        yield _plain_radio(button) if getattr(self.app, "ascii", False) else button
            # What "own" means, in a line of its own below the two choices.
            yield Static(tr("settings.scope_own_hint", platform=self.platform.upper()), id="scope-hint",
                         markup=False)
        with Horizontal(id="settings-columns"):
            with Vertical(id="settings-left"):
                # The delete keywords first: they mark a file before the region priority decides.
                yield Static(tr("settings.delete_keywords"), id="tags-label", markup=False)
                yield Input(", ".join(self.values["delete_tags"]), id="tags")
                yield Static(tr("settings.regions"), id="regions-label", markup=False)
                with Horizontal(id="regions-row"):
                    yield RegionList(id="regions")
                    with Vertical(id="region-buttons"):
                        yield Button(tr("settings.up"), id="region-up", compact=True)
                        yield Button(tr("settings.down"), id="region-down", compact=True)
                        yield Button(tr("settings.remove"), id="region-remove", compact=True)
                with Horizontal(id="new-region-row"):
                    yield Input(id="new-region")
                    yield Button(tr("settings.add"), id="region-add", compact=True)
            with VerticalScroll(id="settings-right"):
                yield Static(tr("settings.language"), markup=False)
                with RadioSet(id="languages"):
                    for code, name in LANGUAGE_NAMES.items():
                        button = RadioButton(name, value=code == self.language, id=f"language-{code}")
                        yield _plain_radio(button) if getattr(self.app, "ascii", False) else button
                yield Static(tr("settings.language_hint"), id="language-hint", markup=False)
                yield Button("ScreenScraper...", id="settings-scraper", compact=True)
                # prefer_zip: which of the two remains when a game exists as a plain file and as a ZIP.
                yield Static(tr("settings.prefer"), id="prefer-label", markup=False)
                with RadioSet(id="prefer"):
                    prefer_zip = bool(self.values["prefer_zip"])
                    for key, value in (("settings.prefer_plain", False), ("settings.prefer_zip", True)):
                        button = RadioButton(tr(key), value=value == prefer_zip, id=f"prefer-{str(value).lower()}")
                        yield _plain_radio(button) if getattr(self.app, "ascii", False) else button
                # prefer_played: do favorites and played games (gamelist.xml) override the priority?
                yield Static(tr("settings.played"), id="played-label", markup=False)
                with RadioSet(id="played"):
                    prefer_played = bool(self.values["prefer_played"])
                    for key, value in (("settings.played_keep", True), ("settings.played_note", False)):
                        button = RadioButton(tr(key), value=value == prefer_played,
                                             id=f"played-{str(value).lower()}")
                        yield _plain_radio(button) if getattr(self.app, "ascii", False) else button
        yield Static(tr("settings.tui_hint"), id="settings-hint", markup=False)

    def on_mount(self) -> None:
        self._show_regions(0 if self.regions else None)
        self.set_focus(self.query_one("#new-region", Input))  # as in the window

    # The values, as the window's panel gives them ----------------------------------------------

    def language_code(self) -> str:
        return self.language

    def region_list(self) -> list[str]:
        return list(self.regions)

    def tag_list(self) -> list[str]:
        return [tag.strip() for tag in self.query_one("#tags", Input).value.split(",") if tag.strip()]

    def prefers_zip(self) -> bool:
        return self.query_one("#prefer-true", RadioButton).value

    def prefers_played(self) -> bool:
        return self.query_one("#played-true", RadioButton).value

    # Editing the regions ---------------------------------------------------------------------

    def _show_regions(self, highlighted: int | None) -> None:
        listing = self.query_one("#regions", RegionList)
        listing.clear_options()
        listing.add_options([Text(region) for region in self.regions])  # Text: "[" stays literal
        if self.regions and highlighted is not None:
            listing.highlighted = max(0, min(highlighted, len(self.regions) - 1))

    def _highlighted(self) -> int | None:
        index = self.query_one("#regions", RegionList).highlighted
        return index if index is not None and 0 <= index < len(self.regions) else None

    def action_move_region(self, step: int) -> None:
        index = self._highlighted()
        if index is None or not 0 <= index + step < len(self.regions):
            return
        self.regions.insert(index + step, self.regions.pop(index))
        self._show_regions(index + step)

    def action_remove_region(self) -> None:
        index = self._highlighted()
        if index is not None:
            del self.regions[index]
            self._show_regions(index)

    def add_region(self) -> None:
        field = self.query_one("#new-region", Input)
        region = field.value.strip()
        if not region:
            return
        existing = [index for index, other in enumerate(self.regions) if other.casefold() == region.casefold()]
        if existing:
            self._show_regions(existing[0])  # Already in the list: show it instead of adding it twice.
        else:
            self.regions.append(region)
            self._show_regions(len(self.regions) - 1)
        field.value = ""

    # Buttons and keys --------------------------------------------------------------------------

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if event.input.id == "new-region":
            self.add_region()

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        event.stop()  # not the app's views
        if event.radio_set.id == "languages":
            self.language = event.pressed.id.removeprefix("language-")
        elif event.radio_set.id == "scope":
            self._scope_changed(event.pressed.id == "scope-own")

    def _scope_changed(self, own: bool) -> None:
        """Default or own: the fields show the values of that choice (own starts from the default)."""
        from workbench_db import settings_for

        from workbench_db import settings_location

        self.own = own
        values, _own = settings_for(self.config_file, self.root_folder, self.platform, own=own)
        self.query_one("#settings-file", Static).update(settings_location(self.config_file, self.root_folder, own))
        self.regions = list(values["region_priority"])
        self._show_regions(0 if self.regions else None)
        self.query_one("#tags", Input).value = ", ".join(values["delete_tags"])
        self.query_one("#prefer-true", RadioButton).value = bool(values["prefer_zip"])
        self.query_one("#prefer-false", RadioButton).value = not values["prefer_zip"]
        self.query_one("#played-true", RadioButton).value = bool(values["prefer_played"])
        self.query_one("#played-false", RadioButton).value = not values["prefer_played"]

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        actions = {
            "settings-save": self.action_save, "settings-cancel": self.action_cancel,
            "region-up": lambda: self.action_move_region(-1), "region-down": lambda: self.action_move_region(1),
            "region-remove": self.action_remove_region, "region-add": self.add_region,
            "settings-scraper": lambda: self.app.push_form(ScreenScraperScreen()),
        }
        actions[event.button.id]()

    def action_save(self) -> None:
        self.app.save_settings(self)

    def action_cancel(self) -> None:
        """Returns to the list without saving."""
        self.dismiss(None)


class WorkbenchApp(App):
    """The terminal window: the same rows as the Windows window, from top to bottom."""

    TITLE = APP_NAME
    CSS = """
    Screen { background: #000000; color: #ffffff; }
    /* Textual tints the focused widget a little; the list nearly always has the focus, and its
       black would turn dark gray. The focus shows through the cursor, the fields and buttons. */
    *, *:focus, *:focus-within { background-tint: #000000 0%; }
    /* Scroll bars in the window's grays instead of Textual's blue (long notes need the horizontal one). */
    * { scrollbar-background: #000000; scrollbar-background-hover: #000000; scrollbar-background-active: #000000;
        scrollbar-color: #444444; scrollbar-color-hover: #666666; scrollbar-color-active: #888888;
        scrollbar-corner-color: #000000; }
    /* Textual marks the view under its keyboard cursor in blue; the views never get the focus here. */
    #languages > RadioButton.-selected, #prefer > RadioButton.-selected,
    #languages > RadioButton.-selected, #played > RadioButton.-selected,
    #languages > RadioButton.-selected > .toggle--label,
    #prefer > RadioButton.-selected > .toggle--label { background: #000000; }
    #played > RadioButton.-selected > .toggle--label { background: #000000; }
    #title-row { height: 1; background: #222222; color: #ffffff; }
    /* The way on top: the current station filled with its color, black text on it. */
    #way { height: 1; background: #000000; }
    .way-station { width: auto; padding: 0 1; }
    #way.-two > .way-station { padding: 0; }
    .way-arrow { width: 3; content-align: center middle; color: #888888; }
    #way-collection.-active { background: #3fb950; color: #000000; }
    #way-golden.-active { background: #e3b341; color: #000000; }
    #way-devices.-active { background: #58a6ff; color: #000000; }
    .-colors16 #way-collection.-active { background: #00aa00; color: #000000; }
    .-colors16 #way-golden.-active { background: #aa5500; color: #000000; }
    .-colors16 #way-devices.-active { background: #00aaaa; color: #000000; }
    .-colors16 .way-arrow { color: #aaaaaa; }
    MenuScreen { align: center middle; background: #000000 60%; }
    .-colors16 MenuScreen { background: #000000; }
    #menu { height: auto; max-height: 100%; background: #111111; color: #ffffff; border: tall #3fb950; }
    #menu > .option-list--option-highlighted { background: #0a4a8a; color: #ffffff; }
    #menu > .option-list--option-disabled { color: #777777; }
    .-colors16 #menu > .option-list--option-disabled { color: #555555; text-style: none; }
    .-colors16 #menu { background: #000000; color: #aaaaaa; border: tall #00aa00; }
    .-colors16 #menu > .option-list--option-highlighted { background: #00aaaa; color: #000000; text-style: none; }
    #title { width: auto; text-style: bold; padding: 0 1; }
    #version { width: auto; padding: 0 1; color: #aaaaaa; }
    #folder { width: 1fr; text-align: right; padding: 0 1; }
    #info-row { height: auto; margin-top: 1; }
    #info { width: auto; padding: 0 2 0 1; }
    #gamelist-line { height: auto; padding: 0 1; margin-bottom: 1; color: #888888; display: none; }
    #short-keys { width: 1fr; height: auto; padding: 0 1; }
    #keys-head { height: 1; margin: 1 1 1 1; }
    #keys-title { width: 1fr; }
    #keys-hint { width: auto; color: #aaaaaa; }
    #keys-body { height: 1fr; }
    #info-body { height: 1fr; padding: 0 1; }
    #edit-body { height: 1fr; padding: 0 1; }
    #status.golden-bar { background: #e3b341; color: #000000; }
    #status.devices-bar { background: #58a6ff; color: #000000; }
    #status.working { background: #b00020; color: #ffffff; text-style: bold; }
    StationPage > #status, DatScreen > #status { height: 1; }
    #dat-intro { height: auto; margin: 0 1 1 1; }
    #dat-rule { margin: 0 1; }
    #dat-rule-hint { height: auto; margin: 0 1 1 5; }
    #dat-detail { height: auto; margin: 0 1; }
    DatScreen > #golden-buttons { margin: 0 1 1 1; }
    #device-details { height: auto; margin: 0 1 0 1; border-top: solid #444444; }  /* a line between the groups */
    #device-details > Static { width: 1fr; height: auto; margin-right: 2; }
    #device-bar { height: auto; margin: 0 1 0 1; border-top: solid #444444; }
    #device-bar.below { margin: 1 1 0 1; border-top: none; }  /* one group with the export */
    #device-now { height: auto; margin: 0 1 0 1; display: none; border-top: solid #444444; }
    #device-room { height: 1fr; }
    DevicesScreen #golden-table { height: 100fr; }
    #profile-body { height: 1fr; padding: 0 1; }
    .profile-label { color: #aaaaaa; }  /* the width: the longest label (ProfileScreen.compose) */
    .edit-row > Input.profile-short { width: 12; background: #222222; }  /* short fields stay short (Merkliste 104) */
    /* Each as wide as what goes in, with a grey word when empty: one under the other they no longer look like one
       high field (Merkliste 111) */
    .edit-row > Input.profile-year { width: 7; }
    .edit-row > Input.profile-size { width: 9; }
    .edit-row > Input.profile-stars { width: 11; }
    .profile-dash { width: 3; text-align: center; }
    .profile-hint { width: 1fr; color: #777777; margin-left: 2; }
    .profile-group { margin-top: 1; }
    #profile-keys { color: #888888; padding: 0 1; height: auto; margin-bottom: 1; }
    .edit-row > Button.profile-open { background: #3a3a3a; color: #ffffff; min-width: 24; text-align: left; content-align: left middle; }
    .edit-row > Button.profile-open:focus { background: #58a6ff; color: #000000; }
    .profile-fields { height: auto; margin: 1 0 0 2; }
    /* A box that is not ticked is empty: Textual's shows a dark X (Merkliste 218) */
    .profile-metadata > .toggle--button { color: #333333; background: #333333; }
    .profile-metadata.-on > .toggle--button { color: #ffffff; background: #333333; }
    #profile-lists SelectionList > .selection-list--button,
    #profile-lists SelectionList > .selection-list--button-highlighted { color: #333333; background: #333333; }
    #profile-lists SelectionList > .selection-list--button-selected,
    #profile-lists SelectionList > .selection-list--button-selected-highlighted { color: #ffffff; background: #333333; }
    .-colors16 .profile-metadata > .toggle--button,
    .-colors16 #profile-lists SelectionList > .selection-list--button,
    .-colors16 #profile-lists SelectionList > .selection-list--button-highlighted { color: #aaaaaa; background: #aaaaaa; }
    .-colors16 .profile-metadata.-on > .toggle--button,
    .-colors16 #profile-lists SelectionList > .selection-list--button-selected,
    .-colors16 #profile-lists SelectionList > .selection-list--button-selected-highlighted { color: #000000; background: #aaaaaa; }
    .-colors16 .edit-row > Button.profile-open { background: #aaaaaa; color: #000000; }
    .-colors16 .edit-row > Button.profile-open:focus { background: #00aaaa; color: #000000; }
    #profile-metadata-grid, #profile-transfer-grid { layout: grid; grid-size: 3; grid-columns: auto; grid-gutter: 0 2; width: auto;
                             height: auto; }
    .profile-metadata { width: auto; }
    #profile-lists { height: 16; margin-top: 1; }  /* smaller, so that the fields above have room (Merkliste 104) */
    #profile-lists > Vertical { margin-right: 2; }
    .profile-list-label { height: auto; color: #aaaaaa; }
    .edit-row > Button.profile-choose { margin-left: 2; min-width: 10; }
    #profile-lists SelectionList { height: 1fr; background: #111111; }
    .edit-row { height: auto; }
    .edit-row > Input { width: 1fr; background: #222222; }
    .edit-row > TextArea { width: 1fr; height: 4; background: #222222; }
    .edit-row > Select { width: 1fr; }
    .edit-label { width: 29; color: #aaaaaa; }
    #edit-body > DotSwitch { margin-left: 29; }
    #edit-body > Checkbox { margin-left: 29; }
    #edit-buttons { height: auto; margin-top: 1; }
    #edit-buttons > Button { margin-right: 2; }
    #keys-columns { height: auto; }
    .keys-column { width: auto; height: auto; padding: 0 6 1 1; }
    #games { height: 1fr; background: #000000; }
    #games > .datatable--header { background: #222222; color: #ffffff; text-style: bold; }
    #games > .datatable--cursor { background: #0a4a8a; color: #ffffff; }
    #games > .datatable--moved { background: #5c4400; }
    #games > .datatable--selected { background: #0a4a8a; color: #ffffff; }
    #nothing { height: 1fr; content-align: center middle; text-style: bold; display: none; }
    #progress { height: 1; padding: 0 1; display: none; }
    #progress Bar > .bar--bar, #progress Bar > .bar--complete, #progress Bar > .bar--indeterminate {
        color: #1a7f37; background: #222222;
    }
    #filter-row, #platform-filter-row { height: 1; padding: 0 1; }
    #filters { background: #3a3a3a; color: #ffffff; padding: 0 1; margin-left: 2; min-width: 0; height: 1; border: none; }
    #filters:hover { background: #555555; }
    #filters.-set { color: #e3b341; }
    .filter-line { height: auto; color: #e3b341; padding: 0 2; display: none; }
    .-colors16 #filters { background: #aaaaaa; color: #000000; text-style: none; }
    .-colors16 #filters.-set { background: #aa5500; color: #000000; }
    .-colors16 .filter-line { color: #ffff55; }
    .filter-key { width: 2; background: #222222; color: #888888; }
    #filter > .input--placeholder, #platform-filter > .input--placeholder { color: #888888; }
    .-colors16 .filter-key { background: #aaaaaa; color: #000000; }
    .-colors16 #filter > .input--placeholder, .-colors16 #platform-filter > .input--placeholder { color: #000000; }
    #filter, #platform-filter { width: 1fr; height: 1; border: none; padding: 0 1; background: #222222; color: #ffffff; }
    #filter:focus, #platform-filter:focus { border: none; background: #333333; }
    #compact { width: auto; height: 1; background: #000000; color: #ffffff; margin-left: 2; }
    #compact > .toggle--button { color: #222222; background: #222222; }
    #compact.-on > .toggle--button { color: #e5383b; background: #222222; }
    .-colors16 #compact { color: #aaaaaa; }
    /* the box is gray, so that it can be seen without its cross as well (Merkliste 210) */
    .-colors16 #compact > .toggle--button { background: #aaaaaa; color: #aaaaaa; }
    .-colors16 #compact.-on > .toggle--button { background: #aaaaaa; color: #000000; }
    #status { height: auto; background: #3fb950; color: #000000; padding: 0 1; }
    QuestionScreen { align: center middle; background: #000000 60%; }
    #question { width: 72; max-width: 100%; height: auto; max-height: 100%; background: #111111;
                border: tall #1a7f37; padding: 1 2; }
    QuestionScreen.kind-warning #question, QuestionScreen.kind-error #question { border: tall #e5383b; }
    #question-head { height: auto; }
    #question-dot { width: 2; color: #1a7f37; }
    QuestionScreen.kind-warning #question-dot, QuestionScreen.kind-error #question-dot { color: #e5383b; }
    #question-title { width: 1fr; text-style: bold; }
    #question-scroll { height: auto; max-height: 70vh; }
    #question-scroll.with-many { max-height: 35vh; }
    #choice-scroll { height: auto; max-height: 35vh; }
    #question-text { margin: 1 1 0 2; }  /* the buttons bring their own line above them (Merkliste 219); a column of air before the scroll bar (Merkliste 101) */
    #question-input { margin: 1 0 0 2; }
    .question-choice { width: auto; height: 1; background: #111111; color: #ffffff; margin-left: 2; }
    .question-choice > .toggle--button { color: #222222; background: #222222; }
    .question-choice.-on > .toggle--button { color: #e5383b; background: #222222; }
    .question-choice:focus { text-style: bold; }
    .question-row { height: 1; }
    #question-buttons { height: auto; margin: 1 0 0 2; }  /* always a line of air, however long the text (219) */
    #question-buttons Button { margin-right: 2; min-width: 8; background: #222222; color: #ffffff; }
    #question-buttons Button:focus { background: #0a4a8a; text-style: bold; }
    SetupScreen { background: #000000; padding: 1 2; }
    #setup-head { height: 1; margin-bottom: 1; }
    #setup-title { width: 1fr; text-style: bold; }
    #setup-body { height: 1fr; }
    #setup-intro, .setup-about, .setup-note { height: auto; margin-bottom: 1; }
    .setup-question { height: auto; text-style: bold; }
    .setup-about { color: #b0b0b0; margin-bottom: 0; }
    .setup-row { height: 1; margin-bottom: 1; }
    .setup-row > Input { width: 1fr; background: #222222; color: #ffffff; }
    .setup-row > Input:focus { background: #333333; }
    .setup-note.-good { color: #3fb950; }
    .setup-note.-note, .setup-note.-known { color: #e3b341; }
    .setup-note.-bad { color: #ff6b6b; }
    .setup-open { margin-bottom: 1; }
    SetupScreen Button { min-width: 10; background: #222222; color: #ffffff; }
    SetupScreen Button:focus { background: #0a4a8a; text-style: bold; }
    #setup-head > Button, .setup-row > Button { margin-left: 2; }
    #setup-bottom { height: auto; margin-top: 1; }
    #setup-next { width: 1fr; height: auto; margin-left: 2; color: #b0b0b0; }
    .-colors16 SetupScreen { background: #000000; color: #aaaaaa; }
    .-colors16 .setup-about, .-colors16 #setup-next { color: #aaaaaa; }
    .-colors16 .setup-note.-good { color: #00aa00; }
    .-colors16 .setup-note.-note, .-colors16 .setup-note.-known { color: #aa5500; }
    .-colors16 .setup-note.-bad { color: #aa0000; }
    .-colors16 SetupScreen Input, .-colors16 SetupScreen Button { background: #aaaaaa; color: #000000; text-style: none; }
    .-colors16 SetupScreen Input:focus, .-colors16 SetupScreen Button:focus { background: #00aaaa; color: #000000; }
    .-colors16 SetupScreen Input > .input--cursor { background: #000000; color: #ffffff; text-style: none; }
    .-colors16 SetupScreen Button:disabled { background: #000000; color: #555555; text-opacity: 100%; opacity: 100%; }
    FolderScreen { background: #000000; padding: 1 2; }
    #folder-head, #folder-path-row { height: 1; margin-bottom: 1; }
    #folder-title { width: 1fr; text-style: bold; }
    #folder-head > Button { margin-left: 2; min-width: 10; background: #222222; color: #ffffff; }
    #folder-head > Button:focus { background: #0a4a8a; text-style: bold; }
    #folder-path-label { width: auto; margin-right: 1; }
    #folder-path { width: 1fr; height: 1; border: none; padding: 0 1; background: #222222; color: #ffffff; }
    #folder-path:focus { border: none; background: #333333; }
    #folder-tree { height: 1fr; background: #000000; }
    #folder-tree > .tree--cursor { background: #0a4a8a; color: #ffffff; }
    #folder-hint { height: auto; margin-bottom: 1; }
    SettingsScreen { background: #000000; padding: 1 2; }
    SettingsScreen Button { background: #222222; color: #ffffff; min-width: 10; }
    SettingsScreen Button:focus { background: #0a4a8a; text-style: bold; }
    SettingsScreen Input { height: 1; border: none; padding: 0 1; background: #222222; color: #ffffff; }
    SettingsScreen Input:focus { border: none; background: #333333; }
    #settings-head { height: 1; margin-bottom: 1; }
    #settings-title { width: 1fr; text-style: bold; margin-right: 2; }
    #settings-file { height: auto; margin-bottom: 1; color: #aaaaaa; }
    #settings-head > Button { margin-left: 2; }
    #settings-columns { height: 1fr; }
    #settings-left { width: 1fr; margin-right: 2; }
    #settings-right { width: 1fr; height: 1fr; }
    #regions-row { height: auto; margin-top: 1; }
    #regions { width: 1fr; max-width: 26; height: auto; min-height: 5; max-height: 9; border: none; background: #222222; }
    #regions:focus { border: none; }
    #regions > .option-list--option-highlighted { background: #0a4a8a; color: #ffffff; }
    #region-buttons { width: 14; height: auto; margin-left: 1; }
    #region-buttons > Button { width: 100%; margin-bottom: 1; }
    #new-region-row { height: 1; margin-top: 1; }
    #new-region { width: 1fr; }
    #new-region-row > Button { margin-left: 1; width: 14; }
    #languages, #prefer { height: auto; border: none; background: #000000; margin-top: 1; }
    #languages, #played { height: auto; border: none; background: #000000; margin-top: 1; }
    #languages:focus-within, #prefer:focus-within { border: none; }
    #languages:focus-within, #played:focus-within { border: none; }
    #languages > RadioButton, #prefer > RadioButton { background: #000000; color: #ffffff; border: none; }
    #languages > RadioButton, #played > RadioButton { background: #000000; color: #ffffff; border: none; }
    #languages > RadioButton > .toggle--button, #prefer > RadioButton > .toggle--button { color: #222222; background: #222222; }
    #languages > RadioButton > .toggle--button, #played > RadioButton > .toggle--button { color: #222222; background: #222222; }
    #languages > RadioButton.-on > .toggle--button, #prefer > RadioButton.-on > .toggle--button { color: #e5383b; background: #222222; }
    #languages > RadioButton.-on > .toggle--button, #played > RadioButton.-on > .toggle--button { color: #e5383b; background: #222222; }
    #language-hint { margin: 1 0 1 0; color: #aaaaaa; }
    #tags-label { margin-bottom: 1; }
    #tags { margin-bottom: 1; }
    #overview-head { height: auto; margin: 1 0; }
    #overview-keys { height: auto; padding: 0 1; }
    #golden-title { width: auto; padding: 0 2 0 1; }
    #overview-title { width: auto; text-style: bold; padding: 0 2 0 1; color: #3fb950; }
    .-colors16 #overview-title { color: #00aa00; }
    #overview-table { height: 1fr; }
    #golden-table { height: 1fr; margin: 0 1; }
    #golden-games { height: 1fr; margin: 0 1; }
    #golden-games-summary { height: auto; margin: 0 1 1 2; }
    #golden-games-hint { height: auto; margin: 1 1 0 2; color: #aaaaaa; }
    /* a grid, so that what does not fit wraps to a further line (columns and height: _wrap_buttons) */
    #overview-buttons, #list-buttons { layout: grid; grid-size: 12; grid-columns: auto; grid-gutter: 0 2; height: 1;
                                       width: 1fr; }
    /* compact buttons have no frame: a lighter surface of their own shows where each begins and ends */
    #golden-buttons { layout: grid; grid-size: 8; grid-columns: auto; grid-gutter: 0 2; height: 1; width: 1fr; }
    #overview-buttons > Button, #edit-buttons > Button, #golden-buttons > Button, #list-buttons > Button, #game-export, #game-list { background: #3a3a3a; color: #ffffff; padding: 0 1;
                                                         width: auto; min-width: 6; }
    #overview-head Button.next-collection, #info-row Button.next-collection { background: #3fb950; color: #000000; }
    #overview-head Button.next-golden, #info-row Button.next-golden { background: #e3b341; color: #000000; }
    #overview-head Button.next-devices { background: #58a6ff; color: #000000; }
    #overview-buttons > Button:hover, #edit-buttons > Button:hover { background: #4a4a4a; }
    #overview-buttons > Button:focus, #edit-buttons > Button:focus, #golden-buttons > Button:focus,
    #list-buttons > Button:focus { background: #0a4a8a; color: #ffffff; text-style: bold; }
    /* Textual fades a disabled button and its words once more, down to nothing: both opacities (Merkliste 210) */
    #overview-buttons > Button:disabled, #edit-buttons > Button:disabled, #golden-buttons > Button:disabled,
    #list-buttons > Button:disabled, #question-buttons Button:disabled {
        background: #2a2a2a; color: #9a9a9a; text-opacity: 100%; opacity: 100%; }
    #overview-table > .datatable--header, #golden-table > .datatable--header,
    #golden-games > .datatable--header { background: #222222; color: #ffffff; text-style: bold; }
    #overview-table > .datatable--cursor, #golden-table > .datatable--cursor,
    #golden-games > .datatable--cursor { background: #0a4a8a; color: #ffffff; }
    #overview-hide { background: #000000; color: #ffffff; }
    #overview-hide > .toggle--button { color: #222222; background: #222222; }
    #overview-hide.-on > .toggle--button { color: #e5383b; background: #222222; }
    .-colors16 #overview-hide { color: #aaaaaa; }
    .-colors16 #overview-hide > .toggle--button { background: #aaaaaa; color: #aaaaaa; }
    .-colors16 #overview-hide.-on > .toggle--button { background: #aaaaaa; color: #000000; }
    #keys-notes-title { margin: 1 1 0 1; }
    #keys-notes { margin: 0 1 0 3; height: auto; }
    .keys-note { height: auto; }
    .keys-bullet { width: 2; }
    .keys-note-text { width: 1fr; height: auto; }
    #overview-status { height: 1; background: #3fb950; color: #000000; padding: 0 1; }
    .-colors16 #overview-status { background: #00aa00; color: #000000; }
    #prefer-label { margin-top: 1; margin-bottom: 1; }
    #played-label { margin-top: 1; margin-bottom: 1; }
    #scope-row { height: auto; }
    #scope-label { width: auto; padding: 0 2 0 0; }
    #scope { height: auto; layout: horizontal; border: none; background: #000000; }
    #scope > RadioButton { background: #000000; margin-right: 2; }
    #scope-hint { height: auto; margin: 0 0 1 2; color: #aaaaaa; }
    #settings-hint { height: auto; margin-top: 1; }
    #settings-scraper { margin-top: 1; width: auto; padding: 0 1; }
    .scraper-text { height: auto; margin-top: 1; }
    .scraper-note { color: #aaaaaa; }
    .scraper-row { height: auto; margin-top: 1; }
    .scraper-row > Button { background: #3a3a3a; color: #ffffff; width: auto; min-width: 6; padding: 0 1;
                            margin-right: 2; }
    .scraper-row > Button:focus { background: #0a4a8a; text-style: bold; }
    .scraper-row > Static { width: 1fr; height: auto; }
    .scraper-row > Input { width: 1fr; margin-right: 2; }
    #scraper-name, #scraper-password { width: 40; }
    #scraper-language { width: 30; }
    #scraper-wanted { layout: grid; grid-size: 3; grid-columns: auto; grid-gutter: 0 3; height: auto; }
    #search-page { height: 1fr; padding: 0 1; }
    #search-result { height: auto; margin: 1 0; }
    #search-hits { height: 2fr; }
    #search-about { height: 1fr; margin-top: 1; }
    #search-details { height: auto; }

    /* 16 colors and the Linux console (class -colors16, see wants_16_colors). The values are
       exactly the 16 standard colors (VGA), so that Rich turns each into its own ANSI color and
       nothing in between: #000000 black, #aa0000 red, #00aa00 green, #aa5500 brown, #0000aa blue,
       #00aaaa cyan, #aaaaaa light gray, #ff5555 bright red, #ffffff white. Backgrounds use only
       the first 8, which is all the console can show. Dark gray would become black, so fields and
       buttons are light gray, and the header is underlined. Nothing is transparent: blending
       would make colors between them. Each rule names the same ids as the normal one, which it
       must outrank. */
    .-colors16 Screen, .-colors16 #games, .-colors16 #languages, .-colors16 #prefer,
    .-colors16 Screen, .-colors16 #games, .-colors16 #languages, .-colors16 #played,
    .-colors16 #folder-tree, .-colors16 #question, .-colors16 QuestionScreen,
    .-colors16 FolderScreen, .-colors16 SettingsScreen { background: #000000; color: #aaaaaa; }
    /* Textual highlights the radio item under the keyboard cursor half-transparently, which would
       make a color between the 16 (the focus tint is off everywhere, see above). */
    .-colors16 #languages > RadioButton.-selected,
    .-colors16 #prefer > RadioButton.-selected,
    .-colors16 #played > RadioButton.-selected,
    .-colors16 RadioButton > .toggle--label { background: #000000; }
    .-colors16 * { scrollbar-background: #000000; scrollbar-background-hover: #000000;
                   scrollbar-background-active: #000000; scrollbar-color: #aaaaaa;
                   scrollbar-color-hover: #ffffff; scrollbar-color-active: #ffffff;
                   scrollbar-corner-color: #000000; }
    /* Black on green: many terminals (PuTTY among them) show ANSI green so light that white
       text on it, such as the folder, is hard to read. */
    .-colors16 #title-row { background: #000000; color: #ffffff; }
    .-colors16 #status { background: #00aa00; color: #000000; }
    .-colors16 #status.golden-bar { background: #aa5500; color: #000000; }
    .-colors16 #status.devices-bar { background: #00aaaa; color: #000000; }
    /* The terminal chooses the shades; red may be light and white gray (MobaXterm), so the letters are black, on
       the bright red: black on the normal one is too dark in most terminals. The Linux console shows the normal
       red for it, the only place with a bright background (Merkliste 210). */
    .-colors16 #status.working { background: #ff5555; color: #000000; text-style: none; }
    .-colors16 #games > .datatable--header, .-colors16 #overview-table > .datatable--header,
    .-colors16 #golden-table > .datatable--header,
    .-colors16 #golden-games > .datatable--header { background: #000000; color: #ffffff; text-style: bold underline; }
    .-colors16 #overview-table, .-colors16 #golden-table, .-colors16 #golden-games { background: #000000;
                                                                                     color: #aaaaaa; }
    .-colors16 #overview-table > .datatable--hover, .-colors16 #golden-table > .datatable--hover,
    .-colors16 #golden-games > .datatable--hover { background: #000000; }
    /* ANSI 3 is brown on the Linux console but yellow in PuTTY and many others: black text on it. */
    .-colors16 #games > .datatable--moved { background: #aa5500; color: #000000; }
    .-colors16 #games > .datatable--cursor, .-colors16 #games > .datatable--selected,
    .-colors16 #overview-table > .datatable--cursor, .-colors16 #golden-table > .datatable--cursor,
    .-colors16 #golden-games > .datatable--cursor,
    .-colors16 #folder-tree > .tree--cursor,
    .-colors16 #regions > .option-list--option-highlighted { background: #00aaaa; color: #000000; text-style: none; }
    .-colors16 #filter, .-colors16 #platform-filter, .-colors16 #folder-path, .-colors16 SettingsScreen Input,
    .-colors16 #regions { background: #aaaaaa; color: #000000; }
    .-colors16 #filter:focus, .-colors16 #platform-filter:focus, .-colors16 #folder-path:focus,
    .-colors16 SettingsScreen Input:focus { background: #00aaaa; color: #000000; }
    .-colors16 #filter > .input--cursor, .-colors16 #platform-filter > .input--cursor, .-colors16 #folder-path > .input--cursor,
    .-colors16 SettingsScreen Input > .input--cursor { background: #000000; color: #ffffff; text-style: none; }
    .-colors16 #filter > .input--selection, .-colors16 #platform-filter > .input--selection, .-colors16 #folder-path > .input--selection,
    .-colors16 SettingsScreen Input > .input--selection { background: #000000; color: #ffffff; }
    .-colors16 #question-buttons Button, .-colors16 #folder-head > Button,
    .-colors16 #overview-buttons > Button, .-colors16 #edit-buttons > Button, .-colors16 #list-buttons > Button,
    .-colors16 #golden-buttons > Button, .-colors16 #game-export, .-colors16 #game-list, .-colors16 SettingsScreen Button { background: #aaaaaa; color: #000000;
                                                                            text-style: none; }
    /* Never bold on black letters: many terminals show bold as the brighter color, black then as gray. A disabled
       button has no surface and dark gray letters (Merkliste 210). */
    .-colors16 #question-buttons Button:disabled, .-colors16 #overview-buttons > Button:disabled,
    .-colors16 #edit-buttons > Button:disabled, .-colors16 #list-buttons > Button:disabled,
    .-colors16 #golden-buttons > Button:disabled { background: #000000; color: #555555; text-opacity: 100%; opacity: 100%; }
    .-colors16 #device-details, .-colors16 #device-now, .-colors16 #device-bar { border-top: solid #555555; }
    .-colors16 #device-bar.below { border-top: none; }
    .-colors16 #overview-head Button.next-collection, .-colors16 #info-row Button.next-collection { background: #00aa00; color: #000000; }
    .-colors16 #overview-head Button.next-golden, .-colors16 #info-row Button.next-golden { background: #aa5500;
                                                                                         color: #000000; }
    .-colors16 #overview-head Button.next-devices { background: #00aaaa; color: #000000; }
    .-colors16 #overview-head Button:disabled, .-colors16 #info-row Button:disabled { background: #000000;
                                                                                    color: #555555; }
    .-colors16 #question-buttons Button:focus, .-colors16 #folder-head > Button:focus,
    .-colors16 #overview-buttons > Button:focus, .-colors16 #edit-buttons > Button:focus,
    .-colors16 #golden-buttons > Button:focus, .-colors16 #list-buttons > Button:focus,
    .-colors16 .scraper-row > Button:focus,
    .-colors16 SettingsScreen Button:focus { background: #00aaaa; color: #000000; text-style: underline; }
    .-colors16 #languages > RadioButton,
    .-colors16 #prefer > RadioButton { background: #000000; color: #aaaaaa; }
    .-colors16 #played > RadioButton { background: #000000; color: #aaaaaa; }
    .-colors16 #languages > RadioButton > .toggle--button,
    .-colors16 #prefer > RadioButton > .toggle--button { background: #000000; color: #000000; }
    .-colors16 #played > RadioButton > .toggle--button { background: #000000; color: #000000; }
    .-colors16 #languages > RadioButton.-on > .toggle--button,
    .-colors16 #prefer > RadioButton.-on > .toggle--button { background: #000000; color: #ff5555; }
    .-colors16 #played > RadioButton.-on > .toggle--button { background: #000000; color: #ff5555; }
    .-colors16 #folder-tree > .tree--guides, .-colors16 #folder-tree > .tree--guides-hover,
    .-colors16 #folder-tree > .tree--guides-selected { color: #aaaaaa; }
    .-colors16 #question-dot { color: #00aa00; }
    .-colors16 QuestionScreen.kind-warning #question-dot,
    .-colors16 QuestionScreen.kind-error #question-dot { color: #ff5555; }
    .-colors16 #settings-file, .-colors16 #language-hint { color: #aaaaaa; }
    .-colors16 #progress Bar > .bar--bar, .-colors16 #progress Bar > .bar--complete,
    .-colors16 #progress Bar > .bar--indeterminate { color: #00aa00; background: #000000; }

    /* Only ASCII (class -ascii, see wants_ascii): no "…" when a label is too long. */
    .-ascii RadioButton, .-ascii Static, .-ascii Button { text-overflow: clip; }
    .-ascii #device-details, .-ascii #device-now, .-ascii #device-bar { border-top: ascii #555555; }
    .-ascii #device-bar.below { border-top: none; }
    """
    BINDINGS = [
        Binding("q,escape", "escape", show=False),
        # priority: otherwise Tab would move the focus to the next widget, as usual in Textual.
        Binding("tab", "move_game(1)", show=False, priority=True),
        Binding("shift+tab", "move_game(-1)", show=False, priority=True),
        # The keys of the user's concept (2026-11-22): x delete, k keep, Enter execute, s settings,
        # f folder; the old d, p, x (proceed), e, o and the Ctrl keys of the window are gone here.
        Binding("x,X", "demote", show=False),
        Binding("o,O", "overview", show=False),
        Binding("k,K", "promote", show=False),
        Binding("t,T", "swap", show=False),
        Binding("l,L", "open_filters", show=False),
        Binding("n,N", "toggle_no_game", show=False),
        Binding("g,G", "to_golden", show=False),
        Binding("z,Z", "toggle_compact", show=False),
        Binding("1", "choose_view(0)", show=False),
        Binding("2", "choose_view(1)", show=False),
        Binding("3", "choose_view(2)", show=False),
        # Priority: Textual hands each key to the focused widget as soon as it arrives and only later
        # looks at the normal bindings. "/" must move the focus at once, or the letters typed right
        # after it (fast, pasted or sent by tmux) would still reach the list. In the field itself
        # check_action switches it off, so that "/" is typed there; FilterInput handles the way out.
        Binding("slash", "focus_filter", show=False, priority=True),
        # Enter opens the game view (bound in GameTable too, which would otherwise select the row);
        # the cleanup is on F12 since 2026-11-25.
        Binding("enter", "game_view", show=False),
        Binding("f12", "proceed", show=False),
        Binding("f,F", "choose_folder", show=False),
        Binding("s,S", "open_settings", show=False),
        Binding("r,R,f5", "reanalyze", show=False),
        Binding("c,C", "credits", show=False),
        # ? as well: some terminals keep F1 for their own help.
        Binding("f1,question_mark", "show_keys", show=False),
    ]

    def __init__(self, analyze, directory: Path | None, scope: str | None = None, config_file=None,
                 settings_path: Path = SETTINGS_PATH, ascii: bool = False, colors16: bool = False,
                 config_loader=None, practice: Path | None = None):
        super().__init__()
        # --tutorial: the practice folder, Path() while the program has to ask for its place; None without it.
        self.practice = practice
        self.config_loader = config_loader
        self.collection_root = None  # the roms folder of the collection; None for a folder on its own
        self._overview_rows = None  # (roms folder, rows) of the last overview: kept for the way back (Merkliste 61)
        self._batch = None  # the running scan of all platforms: its cancel flag
        # run_tui finds both out for the terminal; tests choose them.
        self.ascii = ascii  # only ASCII characters: Linux console, terminals without UTF-8, --ascii
        self.colors16 = colors16  # ANSI colors instead of the window's: 16 colors, Linux console
        self._scrollbar_renderer = None
        self.analyze = analyze
        self.directory = directory
        self.config_file = config_file
        self.settings_path = settings_path
        self._read_again = False  # what ScreenScraper gave was discarded in the settings
        # Each page's filters, as in the window; a platform's list opens with every game (scope: a state at startup).
        self.filters = {place: workbench_filter.Filters() for place in ("list", "overview", "golden", "games", "devices",
                                                                          "device")}
        self.filters["list"].state = scope if scope in workbench_filter.LIST_STATES else None
        self.list_filter = workbench_filter.ListFilter(self.filters["list"])
        self._platform_name = ""  # of the list, for its line
        self.review = None
        self.game_info = {}  # rom -> what the database knows about it (gamelist.xml, media)
        self.list_sort = load_list_sort(settings_path)  # "name" or "genre" (a click on the heading)
        self.compact = load_compact(settings_path)  # z: only the games' heading rows, without their files
        self.files = {}  # row key -> (game, file)
        self._games = {}  # heading row key -> game
        self._analysis = 0  # Counts analyses, so that a replaced one cannot overwrite the newer result.
        self._case_hints: set[Path] = set()  # roms folders whose hint on case twins was shown in this run
        self._visible = []  # the games shown, in the order of the list
        self._file_keys = {}  # id(entry) -> row key; stays the same for the whole analysis
        self._game_numbers = {}  # id(result) -> the game's number in the row keys
        self.pattern = ""  # the filter the list shows; the field may hold newer text during the delay
        self.opened_at = None  # the game of the search the platform was opened at: Esc leads back to it
        self.go_to = None  # the same until the list has gone there
        self.from_hit = False  # its view lies on the list: Esc leads straight back to the search (Merkliste 253)
        self._games_pattern = ""  # on the page of a golden copy's folder
        self._devices_pattern = ""  # on the page Devices
        self._watch = None  # what is known about the devices (workbench_devices.Watch)
        self._platform_pattern = self._golden_pattern = ""  # the filters of the overview and of the golden copy
        self._filter_timer = None
        self.deleting = False  # While files are deleted in the background, nothing may change the list.
        self.had_errors = False  # A file could not be deleted: the program ends with exit code 1.

    def compose(self) -> ComposeResult:
        with Horizontal(id="title-row"):
            yield Static(APP_NAME, id="title")
            yield Static(self._folder_text(), id="folder", markup=False)
        yield WayRow(workbench_way.COLLECTION)
        with Horizontal(id="filter-row"):
            yield FilterInput(placeholder=tr("window.filter").rstrip(" :"), id="filter", select_on_focus=True)
            yield Static("/", classes="filter-key", markup=False)
            yield _filter_button()
            # z: only the game names
            switch = DotSwitch(tr("window.compact"), self.compact, id="compact", compact=True)
            yield _plain_radio(switch) if self.ascii else switch
        yield Static("", classes="filter-line", markup=False)
        with Horizontal(id="info-row"):
            yield Static("", id="info", markup=False)
            with Horizontal(id="list-buttons"):
                yield Button(_with_key(tr("keys.short.keep"), "k"), id="list-keep", compact=True)
                yield Button(_with_key(tr("keys.short.delete"), "x"), id="list-discard", compact=True)
                yield Button(tr("way.more"), id="list-more", compact=True)
                yield Button(_with_key(tr("swap.button"), "t"), id="list-swap", classes="next-collection",
                             compact=True)
        yield Static("", id="gamelist-line", markup=False)
        table = GameTable(id="games", cursor_type="row", zebra_stripes=False)
        table.add_column(_cell(tr("window.column.file")), key="file")
        table.add_column(_cell(tr("window.column.size"), justify="right"), key="size")
        table.add_column(_cell(tr("window.column.note")), key="note")
        yield table
        # Blinks with the terminal's own blinking (SGR 5), as it blinks in the window. In the text
        # itself: Textual 8.2.8 drops "blink" from a widget's text-style on the way to the screen.
        yield Static(Text(tr("window.nothing_to_do"), style="bold blink"), id="nothing")
        yield ProgressBar(id="progress", show_eta=False)
        yield ShortKeys("list", id="short-keys")
        yield Static("", id="status", markup=False)

    def on_mount(self) -> None:
        if self.colors16:
            self.add_class("-colors16")
        if self.ascii:
            self.add_class("-ascii")
            self.query_one("#progress", ProgressBar).query_one("Bar").bar_renderable = AsciiBar
            # Class-wide in Textual; set back in on_unmount, so that it stays with this program run.
            self._scrollbar_renderer = ScrollBar.renderer
            ScrollBar.renderer = AsciiScrollBarRender
        # Not focusable: the keys must keep acting on the list after a click.
        self.query_one("#compact", Checkbox).can_focus = False
        for button in self.query("#list-buttons > Button"):
            button.can_focus = False
        self.call_after_refresh(self._wrap_list_buttons)
        self.query_one("#games", GameTable).focus()
        directory = self.directory
        if directory is None and self.practice is not None:
            self._set_status(tr("window.choose_folder_status"))
            self.call_after_refresh(self.ask_practice_place if self.practice == Path() else self.begin_practice)
            return
        if directory is None and self.config_loader is not None:
            from workbench_db import start_folder

            directory = start_folder(load_last_collection(self.settings_path))  # a platform: its collection
        if directory is None:
            self._set_status(tr("window.choose_folder_status"))
            self.call_after_refresh(self.action_choose_folder)  # as the window does at the start
        elif self.config_loader is not None and _is_collection(directory):
            self._set_status(tr("overview.loading"))  # shown before the reading begins, which takes seconds
            self.call_after_refresh(self.open_folder, directory, True)  # the overview, once the list is built
        else:
            self.open_folder(directory, True)  # at once, as before: the analysis starts right away

    def on_unmount(self) -> None:
        if self.config_loader is not None:  # the roms folder in use opens again at the next start
            from workbench_db import remember_folder

            remember_folder(self.settings_path, self.collection_root, self.directory)
        if self._scrollbar_renderer is not None:
            ScrollBar.renderer = self._scrollbar_renderer
            self._scrollbar_renderer = None
        import workbench_lock

        workbench_lock.release()

    # Analysis ---------------------------------------------------------------------------------

    def start_analysis(self, rescan: bool = False, full: bool = False) -> None:
        """Analyzes in a background thread, so that the terminal does not hang while reading large ZIPs."""
        self._analysis += 1
        number = self._analysis
        self.review = None
        self._clear_list()
        self._set_status(tr("window.analyzing"))
        progress = self.query_one("#progress", ProgressBar)
        progress.update(total=None, progress=0)
        progress.display = True

        directory = self.directory  # A folder chosen meanwhile starts an analysis of its own.

        def report(done: int, total: int) -> None:
            self.call_from_thread(self._show_progress, number, done, total)

        def work() -> None:
            try:
                review = _call_analyze(self.analyze, directory, report, rescan, full)
            except Exception as error:  # Every error must reach the screen, otherwise it would stay at "Analyzing".
                self.call_from_thread(self._finish_analysis, number, None, str(error) or type(error).__name__)
            else:
                self.call_from_thread(self._finish_analysis, number, review, None)

        self.run_worker(work, thread=True, group="analysis", exit_on_error=False)

    def _show_progress(self, number: int, done: int, total: int) -> None:
        if number != self._analysis:
            return
        self.query_one("#progress", ProgressBar).update(total=max(total, 1), progress=done)
        self._set_status(tr("window.analyzing_progress", done=done, total=total))

    def _finish_analysis(self, number: int, review, error: str | None) -> None:
        if number != self._analysis:
            return  # A newer analysis has replaced this one.
        self.query_one("#progress", ProgressBar).display = False
        if error:
            self._set_status(tr("window.analysis_failed", error=error))
            self.go_to = None
            self.show_message("error", tr("window.analysis_failed_title"), error)
            return
        self.show_review(review)

    def show_review(self, review) -> None:
        self.review = review
        review.confirm_save_files(review.confirmed_saves(self.settings_path))
        # Row keys follow the game's place among all games, so that they stay the same in every view.
        self._file_keys = {}
        self._game_numbers = {}
        for game_index, result in enumerate(review.results):
            self._game_numbers[id(result)] = game_index
            for file_index, entry in enumerate(result.keep + result.marked):
                self._file_keys[id(entry)] = f"g{game_index}f{file_index}"
        from workbench_db import gamelist_summary, load_game_info, platform_label

        self.game_info = load_game_info(self.directory)
        self.list_filter.read(review.results, self.game_info)
        summary = gamelist_summary(self.directory)
        name = self._platform_name = platform_label(self.directory)
        self.query_one("#filter", FilterInput).placeholder = tr("way.search_list", platform=name)
        self.query_one(WayRow).show(workbench_way.COLLECTION)
        self.call_after_refresh(self._wrap_list_buttons)
        line = self.query_one("#gamelist-line", Static)  # a gray line of its own below
        line.update(summary)
        line.display = bool(summary)
        game, self.go_to = self.go_to, None
        result, entry = workbench_search.place_of(self.collection_root, review.results, game) if game else (None, None)
        if result is not None:  # what is typed and chosen for this list must not hide the game
            self._all_games()
        self.show_games()
        if result is not None:
            key = f"g{self._game_numbers[id(result)]}" if self.compact else self._file_keys[id(entry)]
            self._place_cursor(key, {key})
            self.from_hit = True
            self._open_info("game")
        elif game is not None:
            self._set_status(tr("search.gone", game=game.title))

    # The list ---------------------------------------------------------------------------------

    def _clear_list(self) -> None:
        self.files = {}
        table = self.query_one("#games", GameTable)
        table.clear()
        table.set_selection(())
        self._show_nothing_to_do(False)

    def _all_games(self) -> None:
        """Nothing typed, no filter: how every platform opens."""
        self.pattern = self.query_one("#filter", FilterInput).value = ""
        self.filters["list"].clear()

    def _show_count(self, shown: int) -> None:
        """Beside the platform: how many of its games are shown."""
        self._shown = shown
        self.query_one("#info", Static).update(Text.assemble(
            (_plain(self, tr("overview.title") + " ›"), f"bold {_green(self)}"), " ", (self._platform_name, "bold"),
            "  ", (workbench_filter.shown_count(shown, len(self.review.results)), "#aaaaaa")))
        self.call_after_refresh(self._wrap_list_buttons)

    def show_games(self, keep_selection: bool = False) -> None:
        """Fills the list with the games of the current view, as the window does.

        With keep_selection, the rows that are still shown stay selected (after changing the view).
        """
        table = self.query_one("#games", GameTable)
        previous = self.selected_keys() if keep_selection else []
        table.clear()
        table.set_selection(())
        self.files = {}
        self._visible = []
        review = self.review
        _show_filters(self.screen_stack[0], self.filters["list"])
        if review.nothing_to_do() and self.filters["list"].state in (workbench_filter.MARKED, workbench_filter.REMOVED):
            self._show_nothing_to_do(True)
            self._show_count(0)
            self._set_status(tr("window.nothing_to_do_status"))
            return
        self._show_nothing_to_do(False)
        self._visible = self.list_filter.visible(review, self.pattern)
        self._show_count(len(self._visible))
        from workbench_view import name_sort_key

        self._visible.sort(key=lambda result: name_sort_key(result, self.game_info))  # the shown name (Merkliste 59)
        if self.list_sort == "genre" and self.game_info:  # by genre, a click on its heading; names stay in order
            from workbench_genres import sort_key
            from workbench_view import game_genre

            self._visible.sort(key=lambda result: sort_key(game_genre(result, self.game_info)))
        elif self.list_sort in ("rating", "players", "year") and self.game_info:  # best, most players, oldest first
            from workbench_view import fact_sort_key

            self._visible.sort(key=lambda result: fact_sort_key(self.list_sort, result, self.game_info))
        self._fill_table()
        keys = set(self._keys())
        previous = [key for key in previous if key in keys]
        if previous:
            self._place_cursor(previous[-1], previous)
        else:
            self._select_first_file()
        self._update_status()

    def _show_extra_columns(self, keys: list[str]) -> None:
        """The columns at the right edge: name and genre, each only where the platform has some."""
        table = self.query_one("#games", GameTable)
        present = [column.key.value for column in table.ordered_columns][3:]
        if present != keys:
            for key in present:
                table.remove_column(ColumnKey(key))
            for key in keys:  # rating, players and year right-aligned, one below the other
                justify = "right" if key in ("rating", "players", "year") else "left"
                table.add_column(_cell(tr(f"window.column.{key}"), justify=justify), key=key)
        self._show_sort_arrow()
        if not keys:
            table.title_width, table.extra_widths = 0, {}

    _SORTABLE = ("genre", "rating", "players", "year")  # besides the file name: a click on the heading

    def _sortable_shown(self) -> list[str]:
        table = self.query_one("#games", GameTable)
        return [column for column in self._SORTABLE if ColumnKey(column) in table.columns]

    def _sorted_by_genre(self) -> bool:
        return self.list_sort == "genre" and "genre" in self._sortable_shown()

    def _show_sort_arrow(self) -> None:
        table = self.query_one("#games", GameTable)
        up, down = (" ^", " v") if self.ascii else (" ▲", " ▼")
        shown = self._sortable_shown()
        active = self.list_sort if self.list_sort in shown else "name"
        for column in shown:
            arrow = (down if column in ("rating", "players") else up) if column == active else ""
            justify = "left" if column == "genre" else "right"
            table.columns[ColumnKey(column)].label = _cell(tr(f"window.column.{column}") + arrow, justify=justify)
        table.columns[ColumnKey("file")].label = _cell(tr("window.column.file")
                                                       + (up if shown and active == "name" else ""))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        """A click on "Genre" sorts the games by genre, a second one (or a click on "File") by name again."""
        if event.data_table.id != "games":
            return
        event.stop()
        key = event.column_key.value
        if key in self._SORTABLE:
            self.sort_list("name" if self.list_sort == key else key)
        elif key == "file":
            self.sort_list("name")

    def sort_list(self, order: str) -> None:
        """Games by name (the rules' order), by genre, rating, players or year; remembered."""
        shown = self._sortable_shown()
        if self.review is None or self.deleting or not shown or (order != "name" and order not in shown):
            return
        self.list_sort = order
        save_list_sort(self.settings_path, order)
        self.show_games(keep_selection=True)
        if order in ("name", "genre"):
            self._set_status(tr(f"window.sorted_by_{order}"))
        else:
            self._set_status(tr("window.sorted_by_column", column=tr(f"window.column.{order}")))

    def _fill_table(self) -> None:
        from workbench_genres import list_label
        from workbench_view import (
            fact_columns, file_notes, game_facts, game_genre, game_heading, genre_of, heading_note, shown_name,
        )

        table = self.query_one("#games", GameTable)
        table.clear()
        # The name from the gamelist.xml is the game's: it stands in the heading, not in a column.
        genred = any(list_label(genre_of(info)) for info in self.game_info.values())
        extras = fact_columns(self.game_info) + (["genre"] if genred else [])
        self._show_extra_columns(extras)
        blank = ("",) * len(extras)
        self.files = {}
        self._games = {}
        moved = set()
        from workbench_dat import is_verified

        # Before a verified file a check mark, before the others its room; nothing on a platform without a list.
        marks = {True: "v " if self.ascii else "✓ ", False: "  "} if any(
            entry.checked is not None for result in self.review.results for entry in (*result.keep, *result.marked)) \
            else {True: "", False: ""}
        rows = []  # (cells, key); collected first, so that the column widths are known before adding
        for place, result in enumerate(self._visible):
            game_index = self._game_numbers[id(result)]
            self._games[f"g{game_index}"] = result
            if place and not self.compact:  # only the names: one game below the other
                # An empty row between the games: a drawn line would widen the file column to its length.
                rows.append((("", "", "") + blank, f"s{game_index}"))
            # The title row: bold, and dashes up to the right edge, so that a new game stands out.
            note = heading_note(result, self.game_info, self.ascii)  # problems, rating, players, year
            heading = game_heading(result, self.game_info)
            cells = (DashLine(f" {heading} "), DashLine(), DashLine(f" {note} " if note else ""))
            genre = list_label(game_genre(result, self.game_info))
            facts = game_facts(result, self.game_info, self.ascii)
            more = tuple(DashLine(f" {genre} " if genre else "") if key == "genre"
                         # Right-aligned up to the edge, like the heading above (Rich drops its trailing space).
                         else DashLine(f" {facts[key]}" if facts[key] else "", right=True) for key in extras)
            rows.append((cells + more, f"g{game_index}"))
            # Kept files green, marked files red, as in the window; with 16 colors the ANSI ones.
            keep_color, marked_color = ("#00aa00", "#ff5555") if self.colors16 else ("#3fb950", "#ff6b6b")
            entries = [("k", "window.section.keep", "+", f"bold {keep_color}", "window.by_hand_keep", result.keep),
                       ("h", "window.section.marked", "-", marked_color, "window.by_hand_delete", result.marked)]
            for suffix, label, sign, color_style, moved_note, group in entries:
                if not group or self.compact:
                    continue
                rows.append(((_cell("  " + tr(label)), "", "") + blank, f"g{game_index}{suffix}"))
                for entry in group:
                    key = self._file_keys[id(entry)]
                    self.files[key] = (result, entry)
                    if entry.moved:
                        moved.add(key)
                    notes = ([tr(moved_note)] if entry.moved else []) + file_notes(entry, self.game_info) + list(entry.notes)
                    # With 16 colors a moved row is black on brown (yellow in PuTTY): no green or red there.
                    style = color_style
                    if entry.moved and self.colors16:
                        style = "bold" if color_style.startswith("bold") else ""
                    cells = (
                        _cell(f"    {sign} {marks[is_verified(entry)]}{shown_name(entry, self.directory)}", style=style),
                        _cell(format_kb(entry.size()), justify="right", style=style),
                        _cell("; ".join(notes), style="italic") if notes else "",
                    )
                    cells += blank  # the genre stands in the game's heading row
                    rows.append((cells, key))
        widths = [0] * len(table.ordered_columns)
        for cells, _key in rows + [((column.label for column in table.ordered_columns), None)]:
            for index, cell in enumerate(cells):
                text = cell.text if isinstance(cell, DashLine) else str(cell)
                widths[index] = max(widths[index], cell_len(text))
        table.natural = tuple(widths[:3])
        table.extra_widths = {key: min(widths[3 + index], 40) for index, key in enumerate(extras)}
        table.title_width = sum(table.extra_widths.values())
        layout = table.column_layout()
        table.apply_layout(layout)
        # Wrapping rows take as many lines as they need; otherwise every row has one line.
        height = None if layout[3] else 1
        for cells, key in rows:
            if layout[3]:  # wrapped lines go on below the text, not at the edge of the column
                cells = tuple(_hanging(cell, width) if isinstance(cell, Text) and index != 1 else cell
                              for index, (cell, width) in enumerate(zip(cells, layout[:3]))) + tuple(cells[3:])
            table.add_row(*cells, key=key, height=height)
        table.set_moved(moved)
        # A vertical scroll bar may come or go with these rows and change the width.
        table.call_after_refresh(self.list_resized)

    def list_resized(self) -> None:
        """Lays the list out again when the terminal's width calls for other columns."""
        table = self.query_one("#games", GameTable)
        if (self._list_shown() and table.columns_layout is not None
                and table.column_layout() != table.columns_layout):
            self._redraw_keeping_place()

    def _redraw_keeping_place(self, fallback: str | None = None) -> None:
        """Fills the list again; cursor, selection and scroll position stay where they were."""
        table = self.query_one("#games", GameTable)
        cursor, selection, scroll = self.cursor_key(), table.selected, table.scroll_y
        self._fill_table()
        keys = self._keys()
        if cursor not in keys:  # The section row under the cursor has disappeared.
            cursor = fallback if fallback in keys else (keys[0] if keys else None)
        table.set_selection({key for key in selection if key in keys})
        table.scroll_to(y=scroll, animate=False, immediate=True)
        if cursor is not None:
            table.move_cursor(row=table.get_row_index(cursor), scroll=False)

    # Views ------------------------------------------------------------------------------------

    def action_toggle_compact(self) -> None:
        """z: only the game names on and off (the switch below the list does the same)."""
        if self.review is None or self.deleting:
            return
        box = self.query_one("#compact", Checkbox)
        box.value = not box.value  # reaches on_checkbox_changed

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id != "compact":
            return
        event.stop()
        if event.value == self.compact:
            return
        self.compact = event.value
        try:
            save_compact(self.settings_path, self.compact)
        except OSError as error:
            self.show_message("error", tr("window.choice_not_saved"), str(error))
        if self.review is None:
            return
        current = self.cursor_key()
        game = _game_of(current) if current else None
        self.show_games()
        keys = self._keys()
        rows = [key for key in keys if _game_of(key) == game] if game is not None else []
        target = next((key for key in rows if key in (self._games if self.compact else self.files)), None)
        if target is not None:  # the game under the cursor stays under it
            self._place_cursor(target, {target})
        self._set_status(tr("window.compact_on" if self.compact else "window.compact_off"))

    def action_choose_view(self, number: int) -> None:
        """1, 2 and 3 set the state filter of a platform's list: discarded alternatives, not included, all."""
        state = (workbench_filter.MARKED, workbench_filter.REMOVED, None)[number]
        if len(self.screen_stack) == 1 and self.filters["list"].state != state:
            self.filters["list"].state = state
            self.filters_changed()

    def filters_changed(self) -> None:
        """The list with other filters."""
        if self.review is not None:
            self.show_games(keep_selection=True)

    def filter_choices(self, kind: str, page) -> list[tuple]:
        """(value, text) of a filter on this page (None: the list)."""
        if page is None:
            return workbench_filter.choices(kind, "list", self.list_filter.facts())
        if page.PLACE in ("games", "device"):
            from workbench_games_page import facts_of

            games = page.games.values()
            folders = sorted({game.folder for game in games}, key=str.casefold) if page.PLACE == "device" else ()
            return workbench_filter.choices(kind, page.PLACE, [facts_of(game) for game in games], folders)
        rows = page.rows.values()
        if page.PLACE == "golden":
            return workbench_filter.choices(kind, "golden", workbench_search.golden_facts(rows),
                                            workbench_search.makers(rows))
        facts = page.games.facts() if kind in (workbench_filter.GENRE, workbench_filter.YEAR) else ()
        return workbench_filter.choices(kind, "overview", facts, workbench_search.makers(
            row for row in rows if not row.merged_into and not row.parent))

    def _other_platforms(self) -> list:
        if self._overview_rows is None or self._overview_rows[0] != self.collection_root or self.directory is None:
            return []
        return workbench_search.other_platforms(self._overview_rows[1])

    def action_open_filters(self) -> None:
        """l, or the button beside the search: which filter, then its choices."""
        page = self.screen if isinstance(self.screen, PlatformFilter) else None
        if self.deleting or (page is None and (len(self.screen_stack) > 1 or self.review is None)) \
                or getattr(page, "busy", False) or getattr(page, "scanning", False) \
                or getattr(page, "PLACE", None) == "devices":  # they have no filters
            return
        place = page.PLACE if page is not None else "list"
        filters, host = self.filters[place], page or self
        arrow = "›" if not self.ascii else ">"

        def again(entries) -> None:  # the next menu, once this one is closed
            self.call_after_refresh(self.menu, entries)

        def choose(kind, value) -> None:
            filters.set(kind, value)
            host.filters_changed()

        def opener(kind):
            def show() -> None:
                if kind == workbench_filter.PLATFORM and place == "list":
                    again([(label, arrow, lambda rows=rows: again([
                        (_platform_heading(row), "", lambda folder=row.folder: self.jump_to(folder)) for row in rows]))
                        for label, rows in self._other_platforms()])
                    return
                now = getattr(filters, kind)
                values = []
                for heading, items in workbench_filter.menu_groups(kind, place, self.filter_choices(kind, page)):
                    if heading:
                        values.append((heading, "", None, False))
                    indent = "  " if heading else ""
                    values += [(indent + text, "*" if value == now else key, lambda value=value: choose(kind, value))
                               for value, text, key in items]
                again(values)
            return show

        entries = []
        for kind in workbench_filter.KINDS:
            text = workbench_filter.button_text(kind, getattr(filters, kind))
            if kind == workbench_filter.PLATFORM and place == "games":
                continue  # its folders are one Esc away
            if kind == workbench_filter.PLATFORM and place == "list":
                if not self._other_platforms():
                    continue
                text += f": {self._platform_name}"
            entries.append((text, arrow, opener(kind)))
        if filters:
            entries.append((tr("filter.reset"), tr("keys.esc"), lambda: (filters.clear(), host.filters_changed())))
        self.menu(entries)

    def jump_to(self, folder: str) -> None:
        """Another platform's list without the way through the overview."""
        from workbench_db import folder_path, refresh_rows

        left, root = self.directory, self.collection_root
        if left is None or left == folder_path(root, folder):
            return
        rows = self._overview_rows[1]  # what k and x changed on the platform left behind
        self._overview_rows = (root, refresh_rows(root, self.config_loader(), rows, left))
        self._overview_closed((folder, False, False))

    def _update_status(self) -> None:
        self._set_status(workbench_filter.list_status(self.review, self.list_filter, self.pattern, self._shown))

    # Filter -----------------------------------------------------------------------------------

    def _filter_focused(self) -> bool:
        return isinstance(self.focused, FilterInput)

    def _focus_now(self, widget) -> None:
        """Moves the focus at once. focus() waits for the next round of the event loop, and keys
        typed fast (or sent by tmux, or pasted) would still reach the old place: a "d" typed right
        after "/" would then mark a file instead of going into the filter."""
        widget.screen.set_focus(widget)

    def action_focus_filter(self) -> None:
        if isinstance(self.screen, PlatformFilter):
            self.screen.action_focus_filter()
            return
        if len(self.screen_stack) > 1:
            return  # another page lies on the list
        field = self.query_one("#filter", FilterInput)
        self._focus_now(field)
        field.select_all()

    def action_leave_filter(self, clear: bool = False) -> None:
        """Shows the result at once and returns to the list; Esc also clears the filter."""
        field = self.query_one("#filter", FilterInput)
        if clear:
            field.value = ""
        self._apply_filter()
        self._focus_now(self.query_one("#games", GameTable))

    def on_input_changed(self, event: Input.Changed) -> None:
        if self._filter_timer is not None:
            self._filter_timer.stop()
        self._filter_timer = self.set_timer(FILTER_DELAY, self._apply_filter)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.action_leave_filter()

    def _apply_filter(self) -> None:
        if self._filter_timer is not None:
            self._filter_timer.stop()
            self._filter_timer = None
        fields = self.query("#filter")
        if not fields:  # The timer ran out while the program was ending.
            return
        pattern = fields.first(FilterInput).value
        if pattern == self.pattern or self.deleting:  # After deleting, the list is redrawn anyway.
            return
        self.pattern = pattern
        # Rows hidden by the filter leave the selection; D and P should work on what is shown.
        if self.review is not None:
            self.show_games(keep_selection=True)

    # D and P ----------------------------------------------------------------------------------

    def action_demote(self) -> None:
        self._move_selected("demote")

    def action_promote(self) -> None:
        self._move_selected("promote")

    def action_swap(self) -> None:
        """t on a file: it is kept instead of the one kept so far (Merkliste 208)."""
        if not self._list_shown():
            return
        key = self.cursor_key()
        result, entry = self.files.get(key) or (self._games.get(key), None)
        if result is None or len(self.selected_keys()) > 1:
            self._set_status(tr("swap.pick"))
            return
        swapped = self.review.swap(result, entry)
        if isinstance(swapped, str):
            self._set_status(tr(f"swap.{swapped}"))
            return
        self._redraw_keeping_place(fallback=key)
        kept, discarded = swapped
        self._set_status(tr("swap.done", kept=kept.path.name if kept else "-",
                            discarded=discarded.path.name if discarded else "-"))

    def _move_selected(self, move_name: str) -> None:
        """Moves the selected files between Keep and Marked; the selection and the view stay."""
        if not self._list_shown():
            return
        move = getattr(self.review, move_name)
        rows = [key for key in self.selected_keys() if key in self.files]
        changed = False
        for key in rows:
            result, entry = self.files[key]
            changed = move(result, entry) or changed
        if not changed:
            return
        self._redraw_keeping_place(fallback=rows[-1])
        self._update_status()

    # Proceed ----------------------------------------------------------------------------------

    def action_proceed(self) -> None:
        """F12 and Ctrl+L: the golden copy of the game repository is brought up to date in the overview,
        after one question; nothing in the collection is deleted. A folder on its own has no golden copy."""
        if self.review is None or self.deleting:
            return
        if self.collection_root is None:
            self.show_message("info", tr("golden.title"), tr("golden.only_repository"))
            return
        self._show_overview()  # the changes by hand are in the database already
        self.call_after_refresh(self._golden_from_overview)

    def _golden_from_overview(self) -> None:
        if isinstance(self.screen, OverviewScreen):
            self.build_golden(self.screen)

    # Credits ----------------------------------------------------------------------------------

    def action_credits(self) -> None:
        """c: who had the idea and who programmed it, the license and the warning."""
        self.show_message("info", tr("credits.title"), tr("credits.text") + "\n\n" + tr("credits.license"))

    # Analyze again ----------------------------------------------------------------------------

    def action_reanalyze(self) -> None:
        """r and F5 read the folder and the configuration again, as F5 does in the window."""
        if self.directory is None or self.deleting:
            return
        if self.review is not None and self.review.unsaved_moves():
            self.ask("question", tr("window.discard_title"), tr("window.discard_reanalyze"),
                     then=lambda yes: self.start_analysis(rescan=True) if yes else None)
        else:
            self.start_analysis(rescan=True)

    # Folder choice ----------------------------------------------------------------------------

    def action_choose_folder(self) -> None:
        """In a platform of a collection there is no folder to choose: the game repository is switched in
        the overview (f). Elsewhere (at the start) the folder choice opens."""
        if self.config_loader is not None and self.collection_root is not None and not self.overview_open():
            self._set_status(tr("folder.only_overview"))
            return
        if self.folder_open() or self.deleting:
            return
        if self.review is not None and self.review.unsaved_moves():
            self.ask("question", tr("window.discard_title"), tr("window.discard_folder"),
                     then=lambda yes: self._open_folder_choice() if yes else None)
        else:
            self._open_folder_choice()

    def _open_folder_choice(self) -> None:
        """f in the overview: with two or more known game repositories a small menu offers them by name;
        "Other..." (or the only one) opens the folder choice."""
        from workbench_state import known_repositories

        if self.folder_open():
            return
        known = known_repositories(self.settings_path) if self.config_loader is not None else []
        if len(known) < 2:
            self._choose_other()
            return

        def chosen(answer) -> None:
            if answer == "other":
                self._choose_other()
            elif answer is not None:
                self.open_folder(Path(answer))
            elif self.review is None and self.collection_root is not None:
                self.action_overview()

        self.ask("question", tr("repository.switch_title"), tr("repository.switch_question"),
                 (*((repository.name, str(repository.folder)) for repository in known),
                  ("repository.other", "other"), ("settings.cancel", None)), str(known[0].folder), chosen)

    def _choose_other(self) -> None:
        if self.config_loader is not None:
            self.show_setup()
        else:
            self.push_screen(FolderScreen(self.directory or self.practice), self.folder_chosen)

    def show_setup(self, roms: Path | None = None, place: Path | None = None, name: str | None = None,
                   note: str = "") -> None:
        """The page that sets up a game repository, or opens an existing one (Merkliste 328)."""
        def done(answer) -> None:
            if answer is None:
                self._set_status(tr("window.choose_folder_status"))
                self.folder_chosen(None)
            elif answer[0] == "open":
                self.open_folder(answer[1])
            else:
                _create, roms, place, name = answer
                self.create_repository(place, roms, name)

        self._set_status(tr("setup.status"))
        self.push_screen(SetupScreen(self.settings_path, roms, place, name, self.practice, note), done)

    def ask_practice_place(self) -> None:
        """The first start of the tutorial: where to put the practice collection (Merkliste 159)."""
        from make_tutorial_collection import place_below

        place = place_below(Path.home())

        def answered(answer) -> None:
            if answer == "here":
                self.make_practice(place)
            elif answer == "elsewhere":
                self.notify(tr("tutorial.choose"), timeout=6)
                self.push_screen(FolderScreen(Path.home()), lambda folder: self.ask_practice_place()
                                 if folder is None else self.make_practice(place_below(folder)))
            else:
                self.exit()

        self.ask("question", tr("tutorial.title"), tr("tutorial.question", folder=place),
                 (("tutorial.here", "here"), ("tutorial.elsewhere", "elsewhere"), ("settings.cancel", None)),
                 "here", answered)

    def make_practice(self, place: Path) -> None:
        from make_tutorial_collection import open_practice
        from rom_cleanup_workbench import tutorial_language
        from workbench_state import save_practice

        try:
            self.practice = open_practice(place, tutorial_language(self.config_file.own if self.config_file else None))
            save_practice(self.settings_path, self.practice)
        except (OSError, ValueError) as error:
            self.show_message("error", tr("tutorial.title"), str(error), then=lambda _answer: self.ask_practice_place())
            return
        self.begin_practice()

    def begin_practice(self) -> None:
        """Lesson 1: no game repository yet, so the first page opens; its choice begins in the practice folder."""
        if self.config_file is not None:
            self.config_file.follow(self.practice)
        self.show_setup(note=tr("tutorial.begin", folder=self.practice))

    def folder_chosen(self, folder: Path | None) -> None:
        """The analysis starts once a folder is chosen; Cancel leaves everything as it was."""
        if folder is None:
            if self.review is None and self.collection_root is not None:
                self.action_overview()  # Cancel from the overview goes back to it
            return
        self.open_folder(folder)

    def open_folder(self, folder: Path, starting: bool = False) -> None:
        """A game repository or a roms folder opens its overview; any other folder is refused with a note.

        A roms folder without a game repository first gets one (a question). A platform folder of a
        collection opens as part of it, so that q and Esc lead to its overview. The next start without
        a folder opens the game repository (its overview).
        """
        from workbench_db import (
            collection_root, in_use_message, is_collection, originals_of, other_system_message, start_folder,
        )

        if self.config_loader is not None:
            refused = other_system_message(folder)  # created under the other operating system (Merkliste 98)
            if refused is not None:
                self.show_message("error", tr("repository.title"), refused,
                                  then=lambda _answer: self._open_folder_choice())
                return
            originals = originals_of(folder)
            if originals is None and is_collection(folder):
                self.offer_repository(Path(folder))
                return
            if originals is not None:
                if not originals.is_dir():
                    self.show_message("error", tr("repository.title"),
                                      tr("repository.no_originals", originals=originals))
                    return
                folder = originals
            if not is_collection(folder) and collection_root(folder) is None:
                self.show_message("info", tr("repository.title"), tr("folder.no_collection", folder=folder),
                                  then=lambda _answer: self._open_folder_choice())
                return
            in_use = in_use_message(folder)  # open in another program (Merkliste 313)
            if in_use is not None:
                # started twice by mistake: the first one is there, this one goes
                self.show_message("error", tr("repository.title"), in_use, then=lambda _answer, starting=starting: (
                    self.exit(return_code=1) if starting else self._open_folder_choice()))
                return
            if self.config_file is not None:
                self.config_file.follow(folder)  # the tutorial's settings, or one's own (Merkliste 157)
            # a platform of a collection: the game repository, for the overview
            save_last_collection(self.settings_path, start_folder(folder))
        if self.config_loader is not None and is_collection(folder):
            self.collection_root = folder
            self.action_overview()
            return
        self.collection_root = collection_root(folder) if self.config_loader is not None else None
        self.directory = folder
        self.query_one("#folder", Static).update(self._folder_text())
        self.query_one("#games", GameTable).focus()
        self.start_analysis()

    def offer_repository(self, roms: Path) -> None:
        """A roms folder without a game repository next to it: open the one known elsewhere (Merkliste 214), else
        the page that sets one up, with this folder filled in."""
        known = known_repository_of(self.settings_path, roms)
        if known is None:
            self.show_setup(roms)
            return

        def answered(answer) -> None:
            if answer == "open":
                self.open_folder(known.folder)
            elif answer == "another":
                self.show_setup(roms)
            else:
                self._set_status(tr("window.choose_folder_status"))

        self.ask("question", tr("repository.title"), tr("repository.known", roms=roms, folder=known.folder),
                 (("repository.open", "open"), ("repository.another", "another"), ("settings.cancel", None)),
                 "open", answered)

    def create_repository(self, folder: Path, roms: Path, name: str | None = None) -> None:
        """Creates the game repository (a 0.24 database is copied, with a note) and opens its overview."""
        from workbench_db import DATABASE_FOLDER, create_repository

        try:
            repository, taken_over = create_repository(folder, roms, name)
        except (OSError, ValueError) as error:
            self.show_message("error", tr("repository.title"), str(error),  # the page again, as it was filled in
                              then=lambda _answer: self.show_setup(roms, folder, name))
            return
        self.open_folder(repository.folder)
        if taken_over:
            self.show_message("info", tr("repository.title"), tr(
                "repository.taken_over", database=repository.database, old=roms / DATABASE_FOLDER))
        else:
            self.notify(tr("repository.created", folder=repository.folder), timeout=6)

    # The overview -----------------------------------------------------------------------------

    def _settings_platform(self):
        """(roms folder, platform) while a platform of a collection is open; else (None, None)."""
        root, directory = self.collection_root, self.directory
        if root is not None and directory is not None and directory != root and directory.parent == root:
            return root, directory.name
        return None, None

    def overview_open(self) -> bool:
        return isinstance(self.screen, OverviewScreen)

    async def action_escape(self) -> None:
        """q and Esc: from a platform of a collection back to the overview (there they end); otherwise end."""
        on_list = not self.question_open() and len(self.screen_stack) == 1 and self.review is not None
        if on_list and self.query_one("#filter", FilterInput).value:  # first the search, then the filters
            self.action_leave_filter(clear=True)
        elif on_list and self.filters["list"]:
            self.filters["list"].clear()
            self.filters_changed()
        elif self.collection_root is not None and not self.question_open() and len(self.screen_stack) == 1:
            self.action_overview()
        else:
            await self.action_quit()

    def action_overview(self) -> None:
        """o: the platforms of the collection; after changes by hand it asks first."""
        if self.collection_root is None or self.overview_open() or self.deleting or len(self.screen_stack) > 1:
            return
        back_from = self.directory  # the platform shown so far: only it is computed again (Merkliste 61)
        if self.review is not None and self.review.unsaved_moves():
            self.ask("question", tr("window.discard_title"), tr("window.discard_folder"),
                     then=lambda yes: self._show_overview(back_from=back_from) if yes else None)
        else:
            self._show_overview(back_from=back_from)

    def _show_overview(self, message: str | None = None, select: str | None = None,
                       back_from: Path | None = None, kept=()) -> None:
        """select: the platform the cursor starts on; without it the one shown so far, back_from (Merkliste 207)."""
        from workbench_db import folder_key, overview, refresh_rows

        self._analysis += 1  # a running analysis no longer counts
        self.query_one("#progress", ProgressBar).display = False
        self.review = None
        self._clear_list()
        self.directory = self.collection_root
        self.query_one("#folder", Static).update(self._folder_text())
        cached = self._overview_rows if self._overview_rows and self._overview_rows[0] == self.collection_root \
            else None
        try:
            if cached is not None and back_from is not None and back_from != self.collection_root:
                rows = refresh_rows(self.collection_root, self.config_loader(), cached[1], back_from)
            else:
                rows = overview(self.collection_root, self.config_loader())
            self._overview_rows = (self.collection_root, rows)
        except (OSError, ValueError) as error:
            self.show_message("error", tr("window.analysis_failed_title"), str(error))
            return
        screen = OverviewScreen(self.collection_root, rows, message)
        self.from_hit = False
        game, self.opened_at = self.opened_at, None
        if select is None and back_from is not None and back_from != self.collection_root:
            select = folder_key(self.collection_root, back_from)
            if game is not None and (self._platform_pattern.strip() or self.filters["overview"].of_games()):
                select = game.row  # back to the game of the search
        screen.select_after = select
        screen.kept |= set(kept)
        self.push_screen(screen, self._overview_closed)
        self._hint_case_twins(rows)

    def _hint_case_twins(self, rows) -> None:
        """Once per run and game repository: folders whose names differ only in case (mame and MAME)."""
        from workbench_db import case_hint

        if self.collection_root in self._case_hints:
            return
        message = case_hint(rows, self.collection_root)
        if message is None:
            return
        self._case_hints.add(self.collection_root)
        self.show_message("warning", tr("overview.case_title"), message)

    def _overview_closed(self, choice) -> None:
        if choice == "folder":
            self._open_folder_choice()
        elif choice == "sources":
            self.manage_sources()
        elif isinstance(choice, tuple) and choice[0] == "reload":  # n changed a merge: every row anew
            self._show_overview(choice[2], select=choice[1], kept=choice[3])
        elif isinstance(choice, tuple) and choice[0] == "settings":
            self.open_general_settings(select=choice[1])
        elif choice:
            platform, rescan, full = choice
            if self.go_to is None:
                self.opened_at = None
            from workbench_db import folder_path

            self._all_games()
            self.directory = folder_path(self.collection_root, platform)
            self.query_one("#folder", Static).update(self._folder_text())
            self.query_one("#games", GameTable).focus()
            self.start_analysis(rescan=rescan, full=full)

    def scan_all(self, screen: OverviewScreen, full: bool, only: str | None = None, outdated: bool = False) -> None:
        """Scans every platform in a background thread (with only: that one, r; outdated: those that changed or
        were never scanned); each is saved at once;
        nothing is deleted. The overview stays."""
        import threading

        from workbench_db import ScanCancelled, scan_all

        cancel = threading.Event()
        self._batch = cancel
        screen.set_scanning(True)
        if only is None:  # the overview that shows the result is a new screen: the line goes with this one
            self._show_banner(screen, tr("scan_all.patience"))
        root = self.collection_root
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            self._batch = None
            screen.set_scanning(False)
            screen.show_status(tr("window.analysis_failed", error=str(error) or type(error).__name__))
            return

        def report(platform, number, count, done, total):
            if cancel.is_set():
                raise ScanCancelled
            self.call_from_thread(screen.show_progress, tr("overview.scanning", platform=platform, done=done,
                                                           total=total, number=number, count=count),
                                  *scan_share(number, count, done, total))

        def work() -> None:
            try:
                finished = scan_all(root, full=full, progress=report, config=config, only=only, outdated=outdated,
                                    finished_row=lambda row: self.call_from_thread(screen.set_row, row))
                message = tr("overview.scan_finished", count=len(finished))
            except ScanCancelled:
                message = tr("overview.scan_cancelled")
            except Exception as error:  # every error must reach the screen
                message = tr("window.analysis_failed", error=str(error) or type(error).__name__)
            self.call_from_thread(self._scan_all_finished, screen, message, only)

        self.run_worker(work, thread=True, group="scan-all", exit_on_error=False)

    def _show_banner(self, screen: OverviewScreen, text: str) -> Static:
        """A red line above the overview's table while long work runs (scan all, golden copy, export, enrich);
        it goes with the screen, or the caller removes it."""
        line = Static(text, id="overview-banner", markup=False)
        # With 16 colors black on bright red, as the status line at work (see the CSS, Merkliste 210); bold black
        # would be gray in many terminals.
        line.styles.background = "#ff5555" if self.colors16 else "darkred"
        line.styles.color = "#000000" if self.colors16 else "white"
        line.styles.text_style = "none" if self.colors16 else "bold"
        line.styles.padding = (0, 1)
        screen.mount(line, before=screen.query_one("#overview-table"))
        return line

    def _in_background(self, screen: OverviewScreen, work, finished, banner: str | None = None) -> None:
        """Runs work(report) in a thread; report(text, done, total) shows the progress at the bottom of the
        overview. finished(result, error) follows in the main thread. Meanwhile the overview is locked. The golden
        copy's page shows it in its own status line."""
        if isinstance(screen, StationPage):
            screen._at_work(None, banner or "", work, finished)
            return
        self.deleting = True
        screen.set_scanning(True)
        screen.query_one("#overview-cancel", Button).display = False  # this work is not cancelled halfway
        banner_line = self._show_banner(screen, banner) if banner else None
        last_redraw = 0.0

        def report(text: str, done: int, total: int) -> None:
            nonlocal last_redraw
            now = time.monotonic()
            if done not in (0, total) and now - last_redraw < DELETE_REDRAW:
                return
            last_redraw = now
            self.call_from_thread(screen.show_progress, text, done, total)

        def run() -> None:
            try:
                result, error = work(report), None
            except Exception as problem:  # the overview must not stay locked, whatever happens
                result, error = None, str(problem) or type(problem).__name__
            self.call_from_thread(done, result, error)

        def done(result, error) -> None:
            self.deleting = False
            if banner_line is not None and banner_line.is_attached:
                banner_line.remove()
            if screen.is_attached:
                screen.set_scanning(False)
                screen.show_status("")
            finished(result, error)

        self.run_worker(run, thread=True, group="background", exit_on_error=False)

    def read_overview_behind(self) -> None:
        """The numbers of the overview below another page anew, where they are."""
        from workbench_db import overview

        behind = next((screen for screen in self.screen_stack if isinstance(screen, OverviewScreen)), None)
        if behind is None:
            return
        try:
            rows = overview(self.collection_root, self.config_loader())
        except (OSError, ValueError) as error:
            self.show_message("error", tr("window.analysis_failed_title"), str(error))
            return
        self._overview_rows = (self.collection_root, rows)
        behind.rows = {row.folder: row for row in rows}
        behind._fill()

    def _read_golden_page(self, page, then=None) -> None:
        """After F12 on the golden copy's page: its numbers and those of the overview behind it anew, both where
        they are; then() follows."""
        from workbench_db import overview
        from workbench_golden import golden_overview

        root = self.collection_root

        def read(_report):
            rows = overview(root, self.config_loader())
            states = {row.folder: row.golden for row in rows if getattr(row, "golden", None)}
            return rows, golden_overview(root, states)

        def done(result, error) -> None:
            if error is not None:
                self.show_message("error", tr("window.analysis_failed_title"), error)
                return
            rows, golden = result
            self._overview_rows = (root, rows)
            behind = next((screen for screen in self.screen_stack if isinstance(screen, OverviewScreen)), None)
            if behind is not None:
                behind.rows = {row.folder: row for row in rows}
                behind._fill()
            page.set_rows(golden)
            if then is not None:
                then()

        self._in_background(page, read, done, banner=tr("overview.loading"))

    def build_golden(self, screen) -> None:
        """F12 in the overview or on the golden copy's page (screen): plans the golden copy in the background, asks
        once, then copies; the page stays."""
        from workbench_golden import GoldenOutcome, golden_plan, golden_progress, run_golden

        title = tr("golden.title")
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            self.show_message("error", tr("window.analysis_failed_title"), str(error))
            return

        def again(_answer=None) -> None:  # the planning may have scanned and taken something back
            if isinstance(screen, StationPage):
                self._read_golden_page(screen)

        def planned(plan, error) -> None:
            if error is not None or plan.problem:
                self.show_message("error", title, error or plan.problem, then=again)
                return
            if not plan.has_work():
                self.show_message("info", title, "\n\n".join([tr("golden.nothing"), *plan.left_alone()]), then=again)
                return

            def answered(yes) -> None:
                if not yes or self.deleting:
                    again()
                    return
                self._overview_rows = None  # every platform may change: the overview is computed anew
                self._in_background(screen, lambda report: run_golden(plan, report),
                                    lambda outcome, error: self._golden_finished(
                                        screen, plan, outcome if error is None else GoldenOutcome(errors=[error])),
                                    banner=tr("golden.patience"))

            self.ask("question", title, plan.message(), then=answered)

        self._in_background(screen, lambda report: golden_plan(
            self.collection_root, config, scan=True, **golden_progress(report)), planned, banner=tr("golden.patience"))

    def export_to(self, backend: str, asked: bool = False, profile=None, checked: bool = False) -> None:
        """The dry run in the background, one question with its result, then the copies into Targets. A
        golden copy that is missing or out of date is offered to be updated first, and before that a check of the
        games against the lists, for a device that gets only verified ones (P1; checked: asked already)."""
        from workbench_dat import DEVICE_CHOICES, check_work, device_plan, device_question
        from workbench_cards import OTHER, UNKNOWN
        from workbench_export import (ExportNow, ExportOutcome, card_of, card_question, card_refusal, clear_and_export,
                                      export_plan, foreign_choices, foreign_text,
                                      other_choices, others_question, others_suffice, run_export)
        from workbench_golden import golden_plan, run_golden

        screen = self.screen
        root = self.collection_root
        if not isinstance(screen, DevicesScreen) or root is None or self.deleting:
            return
        title = tr("export.title")
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            self.show_message("error", title, str(error))
            return

        def planned(plan, error) -> None:
            if error is not None or plan.problem:
                self.show_message("error", title, error or plan.problem)
                return
            if not checked and plan.selection is not None and plan.selection.not_checked:
                check = device_plan(root, plan.selection)

                def check_first(answer) -> None:
                    if answer is None:
                        screen.show_status(tr("export.cancelled"))
                    elif answer == "check":  # what it finds may change the golden copy too
                        self._overview_rows = None
                        self._in_background(screen, check_work(check, None, self.config_loader),
                                            lambda _outcome, error: self.export_to(backend, asked, profile, checked=True)
                                            if error is None else self.show_message("error", title, error),
                                            banner=tr("export.checking_games"))
                    else:
                        go_on(plan)

                if check.tasks:
                    self.ask("question", title, device_question(check, plan.selection), DEVICE_CHOICES, "check",
                             then=check_first)
                    return
            go_on(plan)

        def go_on(plan) -> None:
            if plan.outdated and not asked:
                def update(answer) -> None:
                    if answer is None:
                        screen.show_status(tr("export.cancelled"))
                    elif answer == "update":
                        self._overview_rows = None  # every platform may change: the overview is computed anew
                        self._in_background(screen, lambda report: run_golden(golden_plan(root, config, scan=True),
                                                                              report),
                                            lambda _outcome, error: self.export_to(backend, asked=True,
                                                                                   profile=profile, checked=True)
                                            if error is None else self.show_message("error", title, error),
                                            banner=tr("golden.patience"))
                    else:
                        self.export_to(backend, asked=True, profile=profile, checked=True)

                self.ask("question", title, tr("export.outdated", count=len(plan.outdated),
                                               folders=", ".join(_shown_key(key) for key in plan.outdated)),
                         (("export.update_first", "update"), ("export.as_it_is", "go"), ("settings.cancel", None)),
                         "update", then=update)
                return
            if plan.nothing:
                self.show_message("info", title, tr("export.nothing") + "\n\n" + plan.message())
                return

            others: list[str] = []

            def answered(go) -> None:
                if go and go != "clear" and plan.removes_many:  # Merkliste 264
                    self.ask("warning", title, plan.removal_question(),
                             (("export.many_go", True), ("settings.cancel", False)), False, then=confirmed)
                else:
                    confirmed(go)

            def confirmed(go) -> None:
                if not go or self.deleting:
                    screen.show_status(tr("export.cancelled"))
                    return
                now = ExportNow(profile.name if profile is not None else title)
                line = tr("export.updating", name=now.name)  # how far it is stands on the page (Merkliste 287)
                screen.follow(now)

                def short(report):
                    return lambda _text, done, total: report(line, done, total)

                if go == "clear":
                    def finished(result, error) -> None:
                        if error is not None:
                            screen.follow(None)
                            self._export_finished(screen, plan, ExportOutcome(errors=[error]))
                        else:
                            self._export_finished(screen, *result)

                    self._in_background(screen, lambda report: clear_and_export(plan, root, config, profile,
                                                                                         short(report), others, now),
                                        finished, banner=line)
                    return

                def exported(outcome, error) -> None:
                    if error is not None:
                        screen.follow(None)
                    self._export_finished(screen, plan, outcome if error is None else ExportOutcome(errors=[error]))

                self._in_background(screen, lambda report: run_export(plan, short(report), now), exported, banner=line)

            if plan.foreign or plan.clear_others:  # games no export of the profile put there (Merkliste 35)
                def picked(answer) -> None:
                    go, ticked = answer
                    others[:] = [name for (name, _size), tick in zip(plan.others, ticked) if tick]
                    if not go:
                        answered(None)
                    elif others_suffice(plan, others):
                        chosen("clear")
                    else:
                        chosen("others")

                def chosen(answer) -> None:
                    if answer == "others":  # which folders of other platforms are emptied (Merkliste 129)
                        self.push_screen(ChoiceScreen("warning", title, others_question(plan, others),
                                                      (("export.others_next", True), ("settings.cancel", False)), True,
                                                      other_choices(plan, others)), picked)
                    elif answer == "clear":
                        self.ask("warning", title, tr("export.clear_confirm", target=str(plan.target),
                                                      folders=foreign_text(plan, others)),
                                 (("export.clear_go", "clear"), ("settings.cancel", None)), None, then=answered)
                    else:
                        answered(answer)

                self.ask("warning", title, plan.message(), foreign_choices(plan), None, then=chosen)
                return
            self.ask("question", title, plan.message(), (("export.go", True), ("settings.cancel", False)), False,
                     then=answered)

        def dry_run(claim) -> None:
            self._in_background(screen, lambda report: export_plan(root, backend, config, report, profile=profile,
                                                                   claim=claim),
                                planned, banner=tr("export.dry_run"))  # nothing copied yet (Merkliste 36)

        def looked(card, error) -> None:
            """Whose card is in, before the dry run, which can take minutes (Merkliste 264)."""
            if error is not None:
                self.show_message("error", title, error)
            elif card is not None and card.state == OTHER:  # no question: a refusal (Merkliste 299)
                self.show_message("warning", title, card_refusal(card, profile))
                screen.show_status(tr("export.cancelled"))
            elif card is not None and card.state == UNKNOWN:
                text, buttons = card_question(card, profile)
                self.ask("warning", title, text, buttons, None,
                         then=lambda claim: screen.show_status(tr("export.cancelled")) if claim is None else dry_run(claim))
            else:
                dry_run(None)

        self._in_background(screen, lambda report: card_of(root, profile) if profile is not None else None, looked,
                            banner=tr("export.dry_run"))

    def _export_finished(self, screen: "DevicesScreen", plan, outcome) -> None:
        message = outcome.message(plan)
        screen.check(None if screen.profile is None else screen.profile.name)
        screen.show_status(message.split("\n")[0])
        if outcome.errors:
            self.had_errors = True
            self.show_message("warning", tr("export.title"), message)
        else:
            self.show_message("info", tr("export.title"), message)

    def manage_sources(self) -> None:
        """Collections... (Merkliste 50): another roms folder becomes part of the own collection, only in the
        database, under a short name; or one is taken out again. Its folders are only read."""
        from workbench_db import METADATA, Collection, listed_sources

        title = tr("sources.title")
        root = self.collection_root
        with Collection(root) as collection:
            sources, listed = listed_sources(collection)
            donors = collection.donors()
        buttons = (("sources.add", "add"),) + ((("sources.remove", "remove"),) if sources else ()) \
            + (("settings.cancel", None),)

        def back(message: str | None = None) -> None:
            self._show_overview(message)

        def kind_chosen(folder: Path, name: str, kind) -> None:
            if kind is None:
                back()
                return
            try:
                with Collection(root) as collection:
                    collection.add_source(name, folder, kind)
            except ValueError as error:
                self.show_message("info", title, str(error), then=lambda _answer: back())
                return
            back(tr("sources.added_metadata" if kind == METADATA else "sources.added", name=name.strip()))

        def named(folder: Path, name) -> None:
            if name is None:
                back()
                return
            self.ask("question", title, tr("sources.kind_prompt", name=name.strip()),
                     (("sources.kind_whole", "whole"), ("sources.kind_metadata", METADATA),
                      ("settings.cancel", None)), "whole", then=lambda kind: kind_chosen(folder, name, kind))

        def chosen(folder) -> None:
            if folder is None:
                back()
                return
            folder = Path(folder)
            self.push_screen(NameScreen(title, tr("sources.name_prompt", folder=folder), folder.name),
                             lambda name: named(folder, name))

        def removed(name, yes, keep=False) -> None:
            if not yes:
                back()
                return
            with Collection(root) as collection:
                count = collection.remove_source(name, keep=keep)
            back(tr("sources.removed_kept" if keep else "sources.removed", name=name, count=count))

        def to_remove(name) -> None:
            name = (name or "").strip()
            if not name:
                back()
            elif name not in dict(sources):
                self.show_message("info", title, tr("sources.unknown", name=name), then=lambda _answer: back())
            elif name in dict(donors):  # one for its information and media: keep what it filled? (Merkliste 69)
                self.ask("warning", title, tr("sources.remove_donor", name=name),
                         (("sources.remove_keep", True), ("sources.remove_take_back", False),
                          ("settings.cancel", None)), True,
                         then=lambda keep: back() if keep is None else removed(name, True, keep=keep))
            else:
                self.ask("warning", title, tr("sources.remove_confirm", name=name),
                         (("sources.remove", True), ("settings.cancel", False)), False,
                         then=lambda yes: removed(name, yes))

        def answered(choice) -> None:
            if choice == "add":
                self.push_screen(FolderScreen(root.parent), chosen)
            elif choice == "remove":
                self.push_screen(NameScreen(title, tr("sources.remove_prompt"), sources[0][0]), to_remove)
            else:
                back()

        self.ask("question", title, tr("sources.intro", list=listed), buttons, "add", then=answered)

    def merge_platforms(self, screen: OverviewScreen, source: str, target: str) -> None:
        """j on the target: plans that source goes into target in the golden copy; both are analysed as one
        platform from now on. The collection is not changed; j on source takes it back."""
        from workbench_db import plan_merge

        problem = plan_merge(self.collection_root, source, target)
        if problem:
            self.show_message("info", tr("merge.title"), problem)
            return
        if self.screen is screen:
            self.pop_screen()
        self._show_overview(tr("merge.planned", source=source, target=target), select=target)

    def integrate(self, screen: OverviewScreen, folder: str) -> None:
        """j on a collection subfolder: it goes into its platform and is scanned (in the background), or it
        is left out of the golden copy again."""
        from workbench_db import integrate_subfolder

        root = self.collection_root

        def done(target, error) -> None:
            if error is not None:
                self.had_errors = True
                self.show_message("error", tr("merge.title"), str(error))
                return
            if self.screen is screen:
                self.pop_screen()
            self._show_overview(tr("subfolder.integrated", folder=folder, target=target) if target
                                else tr("subfolder.left_out", folder=folder), select=folder)

        joining = screen.rows[folder].merged_into is None  # integrated now: it is scanned, which takes a while
        self._in_background(screen, lambda report: integrate_subfolder(root, folder, lambda done, total: report(
            tr("subfolder.scanning", folder=folder, done=done, total=total), done, total)), done,
            banner=tr("subfolder.patience", folder=folder) if joining else None)

    def distribute(self, screen: OverviewScreen, folder: str) -> None:
        """j on a folder of no known system: a mixed folder (Merkliste 68) is spread over the platforms after a
        question with what goes where and what stays out, a spread one taken back; any other folder is the
        first of a merge, as always."""
        from workbench_distribute import check, question, spread, take_back

        root = self.collection_root

        def show(message: str) -> None:
            if self.screen is screen:
                self.pop_screen()
            self._show_overview(message, select=folder)

        def checked(result, error) -> None:
            if error is not None:
                self.had_errors = True
                self.show_message("error", tr("distribute.title"), str(error))
                return
            state, found = result
            if state is None:
                screen.merge_source = folder
                screen.show_status(tr("merge.choose_target", source=folder))
                return
            if state == "distributed":
                def answered(yes) -> None:
                    if yes:
                        take_back(root, folder)
                        show(tr("distribute.taken_back", folder=folder))

                self.ask("question", tr("distribute.title"), tr("distribute.take_back", folder=folder),
                         then=answered)
                return

            def answered(yes) -> None:
                if yes:
                    count, out, path = spread(root, folder)
                    show(tr("distribute.done", folder=folder, count=count, out=out, file=path))

            self.ask("question", tr("distribute.title"), question(root, folder, found), then=answered)

        self._in_background(screen, lambda report: (report(tr("distribute.checking", folder=folder), 0, 0),
                                                    check(root, folder))[1], checked)

    def unmerge_platform(self, screen: OverviewScreen, source: str) -> None:
        from workbench_db import unplan_merge

        target = unplan_merge(self.collection_root, source)
        if self.screen is screen:
            self.pop_screen()
        self._show_overview(tr("merge.taken_back", source=source, target=target), select=source)

    def normalize(self, screen: OverviewScreen) -> None:
        """v: plans that the folders of one system go into one, after one question with a check box per
        folder. The collection is not changed."""
        from workbench_db import normalize_plan, run_normalize

        title = tr("normalize.title")
        root = self.collection_root
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            self.show_message("error", title, str(error))
            return

        def planned(plan, error) -> None:
            if error is not None:
                self.show_message("error", title, error)
                return
            if not plan.steps:
                self.show_message("info", title, tr("normalize.nothing"))
                return

            def answered(answer) -> None:
                go, ticked = answer
                if not go or not any(ticked):
                    screen.show_status(tr("normalize.cancelled"))
                    return
                done = run_normalize(plan, ticked)
                if self.screen is screen:
                    self.pop_screen()
                self._show_overview(tr("normalize.done", merged=len(done)))

            self.push_screen(ChoiceScreen("question", title, plan.message(),
                                          (("normalize.go", True), ("settings.cancel", False)), True,
                                          plan.choices()), answered)

        screen.show_status(tr("normalize.checking"))
        self._in_background(screen, lambda report: normalize_plan(root, config), planned)

    def assign_system(self, screen: OverviewScreen, platform: str) -> None:
        """Asks which system the platform holds; empty: recognized by the folder's name again."""
        from workbench_db import assign_system

        row = screen.rows[platform]
        now = getattr(row, "system", None) or tr("system.none")

        def named(name) -> None:
            if name is None:
                return
            new_row, message = assign_system(self.collection_root, platform, name, self.config_loader())
            if new_row is None:
                self.show_message("info", tr("system.title"), message)
                return
            screen.rows[platform] = new_row
            screen.select_after = platform
            screen._fill(message)

        self.push_screen(NameScreen(tr("system.title"), tr("system.prompt", platform=platform, now=now),
                                    row.system if getattr(row, "system_by_hand", False) else ""), named)

    def rename_platform(self, screen: OverviewScreen, old: str) -> None:
        """F2: the name a folder without a known system gets in the golden copy. Only planned; an empty name
        takes it back. The collection is not changed."""
        from workbench_db import plan_name

        title = tr("rename.title")
        row = screen.rows.get(old)
        if getattr(row, "system", None):
            self.show_message("info", title, tr("rename.has_system", folder=old, system=row.system))
            return
        now = getattr(row, "golden_name", None) or old

        def named(new) -> None:
            if new is None or new.strip() == now:
                screen.show_status(tr("rename.cancelled"))
                return
            problem = plan_name(self.collection_root, old, new, self.config_loader())
            if problem:
                self.show_message("info", title, problem)
                return
            new = new.strip()
            if self.screen is screen:
                self.pop_screen()
            self._show_overview(tr("rename.planned", old=old, new=new) if new and new != old else
                                tr("rename.taken_back", old=old), select=old)

        self.push_screen(NameScreen(title, tr("rename.prompt", old=old), now), named)

    def _golden_finished(self, screen, plan, outcome) -> None:
        self.deleting = False
        message = outcome.message(plan)

        def say() -> None:
            self.show_message("warning" if outcome.errors else "info", tr("golden.title"), message)

        self.had_errors = self.had_errors or bool(outcome.errors)
        if isinstance(screen, StationPage):
            self._read_golden_page(screen, then=say)
            return
        if self.screen is screen:
            self.pop_screen()
        self._show_overview(message.split("\n")[0])
        say()

    def cancel_scan_all(self) -> None:
        if self._batch is not None:
            self._batch.set()

    def _scan_all_finished(self, screen: OverviewScreen, message: str, select: str | None = None) -> None:
        self._batch = None
        if self.screen is screen:
            self.pop_screen()
        self._show_overview(message, select or screen.selected())

    # Settings ---------------------------------------------------------------------------------

    def action_open_settings(self) -> None:
        """e and Ctrl+E show the settings in place of the list; Esc or Ctrl+E again close them."""
        if self.config_file is None or self.settings_open() or self.folder_open() or self.deleting:
            return
        try:
            screen = SettingsScreen(self.config_file, *self._settings_platform())
        except ValueError as error:
            # A broken file is not overwritten: It may contain entries the settings do not know.
            self.show_message("error", tr("settings.error_title"), str(error))
            return
        self.push_screen(screen, self._settings_closed)

    def _settings_closed(self, _result) -> None:
        self._focus_now(self.query_one("#games", GameTable))
        if self._read_again and self.directory is not None:
            self.start_analysis()  # files that were no game count again
        self._read_again = False

    def open_general_settings(self, select: str | None = None) -> None:
        """s in the overview: the general settings (Merkliste 102). Afterwards the overview again, computed anew
        when the rules changed."""
        if self.config_file is None:
            self._show_overview(select=select)
            return
        try:
            screen = SettingsScreen(self.config_file, None, None)
        except ValueError as error:
            self.show_message("error", tr("settings.error_title"), str(error),
                              then=lambda _answer: self._show_overview(select=select))
            return
        screen.from_overview = True
        self.push_screen(screen, lambda _result: self._show_overview(select=select))

    def save_settings(self, screen: SettingsScreen) -> None:
        """Writes the settings, as the window does; a new priority or new tags take effect at once."""
        from workbench_db import save_settings_for

        language, regions, tags = screen.language_code(), screen.region_list(), screen.tag_list()
        prefer_zip, prefer_played = screen.prefers_zip(), screen.prefers_played()
        before = screen.values
        rules_changed = (regions != before["region_priority"] or tags != before["delete_tags"]
                         or prefer_zip != before["prefer_zip"] or prefer_played != before["prefer_played"]
                         or screen.own != screen.own_before)

        def write() -> None:
            try:
                save_settings_for(self.config_file, screen.root_folder, screen.platform, screen.own, language,
                                  regions, tags, prefer_zip, prefer_played)
            except (OSError, ValueError) as error:
                self.show_message("error", tr("settings.error_title"), str(error))  # the settings stay open
                return
            screen.dismiss(None)
            if language != before["language"]:
                # The open program keeps its language, so that the list and its notes match.
                self.show_message("info", tr("settings.restart_title"), tr("settings.language_hint"))
            if rules_changed and self.directory is not None and not getattr(screen, "from_overview", False):
                self.start_analysis()

        if rules_changed:
            self._overview_rows = None  # other rules: every platform's numbers change
        if rules_changed and self.review is not None and self.review.unsaved_moves():
            self.ask("question", tr("window.discard_title"), tr("settings.discard"),
                     then=lambda yes: write() if yes else None)
        else:
            write()

    # Cursor and selection ---------------------------------------------------------------------

    def _keys(self) -> list[str]:
        return [row.key.value for row in self.query_one("#games", GameTable).ordered_rows]

    def cursor_key(self) -> str | None:
        """The row under the cursor; None when the list is empty."""
        table = self.query_one("#games", GameTable)
        if not table.row_count:
            return None
        return table.ordered_rows[table.cursor_row].key.value

    def selected_keys(self) -> list[str]:
        """The selected rows from top to bottom (D and P will work on the file rows among them)."""
        selected = self.query_one("#games", GameTable).selected
        return [key for key in self._keys() if key in selected]

    def _place_cursor(self, key: str, selection) -> None:
        table = self.query_one("#games", GameTable)
        table.set_selection(selection)
        table.move_cursor(row=table.get_row_index(key))

    def _select_first_file(self) -> None:
        rows = self._games if self.compact else self.files
        first = next((key for key in self._keys() if key in rows), None)
        if first:
            self._place_cursor(first, {first})

    def action_move_cursor(self, step: int, extend: bool) -> None:
        """Moves the selection across the empty rows; with extend it grows or shrinks, as in the window."""
        if not self._list_shown():
            return
        keys = self._keys()
        current = self.cursor_key()
        index = keys.index(current) + step
        while 0 <= index < len(keys) and _game_of(keys[index]) is None:
            index += step
        if not 0 <= index < len(keys):
            return
        target = keys[index]
        selected = set(self.query_one("#games", GameTable).selected)
        if not extend:
            selected = {target}
        elif target in selected:
            selected.discard(current)  # Backwards: The selection shrinks again.
        else:
            selected.add(target)
        self._place_cursor(target, selected)

    def action_move_game(self, step: int) -> None:
        """Jumps to the neighboring game and selects its first file, so that D and P work at once."""
        if self._list_shown():
            self._neighbor_game(step)

    def _neighbor_game(self, step: int) -> None:
        keys = self._keys()
        current = self.cursor_key()
        game = _game_of(current) if current else None
        if game is None and current:
            game = _game_of(keys[keys.index(current) - 1])  # an empty row belongs to the game above it
        games = sorted({_game_of(key) for key in keys} - {None})
        if not games:
            return
        place = games.index(game) + step if game is not None else 0
        if not 0 <= place < len(games):
            return
        target = games[place]
        rows = [key for key in keys if _game_of(key) == target]
        row = next((key for key in rows if key in self.files), rows[0])
        self._place_cursor(row, {row})
        table = self.query_one("#games", GameTable)
        # First the end, then the title: This shows the whole game if it fits.
        table.call_after_refresh(self._show_rows, rows[-1], rows[0])

    def _show_rows(self, *keys: str) -> None:
        table = self.query_one("#games", GameTable)
        for key in keys:
            if key in table.rows:
                _x, y, width, height = table._get_row_region(table.get_row_index(key))
                region = Region(int(table.scroll_x), y, width, height)
                table.scroll_to_region(region, animate=False, spacing=table._get_fixed_offset(), force=True,
                                       immediate=True)

    def _list_shown(self) -> bool:
        return self.review is not None and self.query_one("#games", GameTable).row_count > 0

    def _show_nothing_to_do(self, shown: bool) -> None:
        self.query_one("#games", DataTable).display = not shown
        self.query_one("#nothing", Static).display = shown

    # Questions and messages -------------------------------------------------------------------

    def ask(self, kind: str, title: str, message: str, buttons=YES_NO, default=False, then=None) -> None:
        """Shows a question over the list; then(value) receives the answer.

        Textual cannot wait here as Tk does, so the answer arrives in the callback. Meanwhile the
        list is locked (check_action), so that nothing changes behind the question.
        """
        self.push_screen(QuestionScreen(kind, title, message, buttons, default), then)

    def show_message(self, kind: str, title: str, message: str, then=None) -> None:
        self.ask(kind, title, message, OK, None, then)

    def question_open(self) -> bool:
        return isinstance(self.screen, (QuestionScreen, MenuScreen))

    # The way: Collection, Golden Copy, Devices ------------------------------------------------

    def way_facts(self) -> tuple | None:
        """workbench_way.way_facts of the open collection; None where its drive is away."""
        try:
            return workbench_way.way_facts(self.collection_root) if self.collection_root is not None else None
        except OSError:
            return None

    def way_details(self) -> dict[str, str]:
        """What stands at each station; empty for a folder that belongs to no collection."""
        if self.collection_root is None:
            return dict.fromkeys(workbench_way.STATIONS, "")
        rows = next((screen.rows.values() for screen in self.screen_stack if isinstance(screen, OverviewScreen)), None)
        if rows is None and self._overview_rows is not None and self._overview_rows[0] == self.collection_root:
            rows = self._overview_rows[1]
        try:
            return workbench_way.details(rows, self.way_facts() if rows is not None else None,
                                         self.device_watch().outdated())
        except OSError:  # the drive is away: the page says so itself
            return dict.fromkeys(workbench_way.STATIONS, "")

    def push_form(self, form: FormPage, closed=None) -> None:
        """Shows a form; closed(result) as with push_screen, and after it what a click on the way asked for."""
        def after(result) -> None:
            if closed is not None:
                closed(result)
            if form.then is not None:
                self.call_after_refresh(form.then)

        self.push_screen(form, after)

    def go_station(self, station: str) -> None:
        """A click on the way: from the page shown to the one of the station."""
        if self.collection_root is None or self.deleting or self._batch is not None:
            return
        if isinstance(self.screen, FormPage):
            self.screen.leave(lambda: self.go_station(station))
            return
        # what lies on top closes first, as in the window
        while isinstance(self.screen, (GoldenScreen, InfoScreen, DatScreen, DatPreviewScreen)):
            self.screen.action_close()
        screen, devices = self.screen, station == workbench_way.DEVICES
        if isinstance(screen, StationPage):
            if screen.busy:
                return
            if station == workbench_way.COLLECTION:
                screen.dismiss(None)
            elif station != screen.station():
                self.show_devices(screen) if devices else self.show_golden(screen)
        elif isinstance(screen, OverviewScreen):
            if station != workbench_way.COLLECTION:
                screen.action_golden_view(devices)
        elif len(self.screen_stack) == 1:  # a platform
            self.action_overview()
            if isinstance(self.screen, OverviewScreen) and station != workbench_way.COLLECTION:
                self.call_after_refresh(self._station_from_overview, devices)

    def show_devices(self, page) -> "DevicesScreen":
        """The page Devices in place of the golden copy's."""
        self._devices_pattern = ""
        devices = DevicesScreen(page.root_folder, page.rows.values(), page.golden)
        self.switch_screen(devices)
        return devices

    def show_golden(self, page) -> None:
        self._golden_pattern = ""
        self.filters["golden"].clear()
        self.switch_screen(GoldenOverviewScreen(page.root_folder, page.rows.values(), page.golden))

    def device_watch(self):
        """What is known about the devices of this collection; it stays while other pages are shown."""
        from workbench_devices import Watch

        if self._watch is None or self._watch.root != self.collection_root:
            if self._watch is not None:
                self._watch.cancel()
            self._watch = Watch(self.collection_root)
        return self._watch

    def open_games(self, page, golden, root, at: str | None, closed=None) -> None:
        """The games of a folder of the golden copy or of a device; at: the one of the search it opens at."""
        self._games_pattern = ""  # the page opens with everything it has
        self.filters["device" if page.device else "games"].clear()
        screen = GoldenScreen(page, golden, root)
        screen.start_at = at
        self.push_screen(screen, closed)

    def _station_from_overview(self, devices: bool) -> None:
        if isinstance(self.screen, OverviewScreen):
            self.screen.action_golden_view(devices)

    def menu(self, entries) -> None:
        """More on a page: (text, key, what it does[, whether it can be chosen, tooltip]). Afterwards the keys belong to the table again, not to the
        button that was clicked (Merkliste 223)."""
        if isinstance(self.screen, ModalScreen):  # clicked twice: it is open already (Merkliste 227)
            return
        table = next((table for table in self.screen.query(DataTable) if table.display), None)
        if table is not None and isinstance(self.screen.focused, Button):
            self.screen.set_focus(table)
        self.push_screen(MenuScreen(entries), lambda index: entries[index][2]() if index is not None else None)

    def action_more(self) -> None:
        """More on the page of a platform."""
        def act(action):
            return lambda: self.run_worker(self.run_action(action), exit_on_error=True)

        entries = [(tr("keys.short.cleanup_all"), "F12", act("proceed")),
                   (tr("keys.short.game_info"), "Enter", act("game_view"))]
        if self._in_collection():
            entries.append((tr("way.report"), "", act("report")))
        entries += [(tr("window.button.reanalyze"), "r", act("reanalyze")),
                    (tr("window.button.folder"), "f", act("choose_folder"))]
        if self.config_file is not None:
            entries.append((tr("window.button.settings"), "s", act("open_settings")))
        self.menu([*entries, (tr("keys.short.all"), "F1", act("show_keys"))])

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        action = {"list-keep": "promote", "list-discard": "demote", "list-more": "more",
                  "list-swap": "swap", "filters": "open_filters"}.get(event.button.id)
        if action is not None and not self.deleting and (action == "more" or self.review is not None):
            event.stop()
            await self.run_action(action)

    def on_resize(self, _event) -> None:
        self.call_after_refresh(self._wrap_list_buttons)

    def _wrap_list_buttons(self) -> None:
        OverviewScreen.wrap(self.screen_stack[0].query("#list-buttons") if self.screen_stack else ())

    def folder_open(self) -> bool:
        return any(isinstance(screen, (FolderScreen, SetupScreen)) for screen in self.screen_stack)

    def settings_open(self) -> bool:
        return any(isinstance(screen, SettingsScreen) for screen in self.screen_stack)

    def keys_open(self) -> bool:
        return isinstance(self.screen, (KeysScreen, InfoScreen, EditScreen))

    # Game information: i, n and g in the list --------------------------------------------------

    def _in_collection(self) -> bool:
        """The open folder is a platform of a roms folder (from its overview or opened on its own)."""
        from workbench_db import collection_root

        return self.directory is not None and collection_root(self.directory) is not None

    def _highlighted(self):
        """(game, file) of the cursor's row; a game's heading row (only the names shown) stands for its
        first file, a kept one first."""
        key = self.cursor_key()
        if self.compact and key in self._games:
            result = self._games[key]
            entries = result.keep + result.marked
            return (result, entries[0]) if entries else None
        if key in self.files:
            return self.files[key]
        rows = [key for key in self.selected_keys() if key in self.files]
        return self.files[rows[-1]] if rows else None

    def action_game_view(self) -> None:
        self._open_info("game")

    def action_to_golden(self) -> None:
        """g: the golden copy, from every page as from the overview (Merkliste 259)."""
        self.go_station(workbench_way.GOLDEN)

    def action_report(self) -> None:
        self._open_info("report")

    def wanted(self):
        """What counts as missing in a game's view: the choice in the ScreenScraper settings."""
        from workbench_scrape_run import load_choice

        return load_choice(self.settings_path)[0]

    def _game_blocks(self) -> tuple | None:
        from workbench_view import game_blocks

        highlighted = self._highlighted()
        if highlighted is None:
            return None
        return game_blocks(*highlighted, self.game_info, lambda entry: format_kb(entry.size()), self.directory,
                           self.wanted())

    def page_game(self, view: "InfoScreen", step: int) -> bool:
        """Page Up and Page Down in the game view: the previous or next game of the list; False at its end."""
        before = self.cursor_key()
        self._neighbor_game(step)
        if self.cursor_key() == before:
            return False
        blocks = self._game_blocks()
        if blocks is not None:
            view.show(*blocks)
        return True

    # ScreenScraper ----------------------------------------------------------------------------

    def screenscraper_logins(self, then, refused: str | None = None) -> None:
        """then((the program's login, the user's)); asks for the account first if there is none, or with refused
        (what ScreenScraper said about the one stored, Merkliste 246)."""
        from workbench_scrape_run import developer_login, load_account

        developer = developer_login()
        if developer is None:
            self.show_message("info", "ScreenScraper", tr("scrape.no_access"))
            return
        account = load_account(self.settings_path)
        if account is not None and not refused:
            then((developer, account))
            return

        def saved(yes) -> None:
            account = load_account(self.settings_path)
            if account is not None and (yes or not refused):
                then((developer, account))

        self.push_form(ScreenScraperScreen(refused or tr("scrape.no_account")), saved)

    def search_screenscraper(self, folder: str, rom: str, filled) -> None:
        """The user picks the game at ScreenScraper; filled(gift) follows if it gave something."""
        from workbench_scrape_run import languages_of, load_choice, one_game, shown_name
        from workbench_screenscraper import Client

        def search(logins) -> None:
            wanted, language = load_choice(self.settings_path)
            try:
                one = one_game(self.collection_root, folder, rom, wanted, languages_of(language), self.config_loader())
            except (OSError, ValueError) as error:
                self.show_message("error", "ScreenScraper", str(error))
                return
            if one.system is None:
                self.show_message("info", "ScreenScraper", tr("scrape.no_system", names=_shown_key(folder)))
            elif not one.gaps:
                self.show_message("info", "ScreenScraper", tr("scrape.search.complete"))
            else:
                stop = threading.Event()
                self.push_form(ScreenScraperSearchScreen(Client(*logins, stop=stop), one, stop),
                               lambda gift: done(gift, wanted) if gift is not None else None)

        def done(gift, wanted) -> None:
            if isinstance(gift, str):  # the account was refused: ask for it, then search again
                self.screenscraper_logins(search, gift)
                return
            filled(gift)
            names = [*gift.values, *(name for name in gift.media if name != "image" or "image" in wanted)]
            self.notify(tr("scrape.search.filled", names=", ".join(map(shown_name, names))), timeout=6)

        self.screenscraper_logins(search)

    def search_listed(self, view: "InfoScreen") -> None:
        """s in the game view of the list; the view stays open and shows what came."""
        from workbench_db import Collection, info_of, load_game_info

        highlighted = self._highlighted()
        if highlighted is None or self.config_loader is None:
            return
        path = highlighted[1].path
        if (info_of(self.game_info, path) or {}).get("kind") == "no_game":
            self.notify(tr("game.no_game"), timeout=3)
            return
        with Collection(self.collection_root) as collection:
            folder, rom = collection.place_of(self.directory, path)

        def filled(_gift) -> None:
            self.game_info = load_game_info(self.directory)
            self._redraw_keeping_place()
            blocks = self._game_blocks()
            if blocks is not None:
                view.show(*blocks)

        self.search_screenscraper(folder, rom, filled)

    def scraped_discarded(self) -> None:
        """Everything from ScreenScraper is gone: the overview and an open platform are read anew."""
        self._overview_rows = None
        self._read_again = True

    def refresh_golden_states(self, folders) -> None:
        """The states of these platforms after a change of the database, on the golden copy's page and in the
        overview behind it; both stay as they are otherwise."""
        from workbench_db import refresh_rows

        overview = next((screen for screen in self.screen_stack if isinstance(screen, OverviewScreen)), None)
        golden = next((screen for screen in self.screen_stack if isinstance(screen, StationPage)), None)
        if overview is None or not folders:
            return
        self._overview_rows = None
        try:
            config, rows = self.config_loader(), list(overview.rows.values())
            for folder in sorted(folders):
                rows = refresh_rows(self.collection_root, config, rows, self.collection_root / folder)
        except (OSError, ValueError) as error:  # the report must come in any case
            self.notify(str(error), severity="error", timeout=8)
            return
        for row in rows:
            if row is not overview.rows.get(row.folder):
                overview.set_row(row)
        if golden is not None:
            for row in golden.rows.values():
                now = overview.rows.get(row.platform)
                if now is not None and row.state != "scraped":
                    row.state = now.golden
            golden.fill()

    def open_game_folder(self) -> None:
        from workbench_golden import open_in_file_manager

        highlighted = self._highlighted()
        if highlighted is not None:
            folder = highlighted[1].path.parent
            error = open_in_file_manager(folder)
            self.notify(tr("golden.view.open_failed", folder=folder, error=error) if error
                        else tr("golden.view.opened", folder=folder), timeout=4)

    def _open_info(self, kind: str) -> None:
        """Everything known about the highlighted game, or the platform's gamelist report."""
        from workbench_db import gamelist_report
        from workbench_view import report_blocks

        if self.review is None:
            return
        if not self._in_collection():
            self._set_status(tr("game.only_collection"))
            return
        if kind == "game":
            shown = self._game_blocks()
            if shown is None:
                self._set_status(tr("game.no_selection"))
                return
            title, subtitle, blocks = shown
        else:
            title, subtitle = tr("report.title", platform=self.directory.name), ""
            blocks = report_blocks(gamelist_report(self.directory))
        self.push_screen(InfoScreen(kind, title, subtitle, blocks, kind == "game" and self.from_hit), self._info_closed)

    def _info_closed(self, result) -> None:
        if result == "edit":
            self._open_edit()
        elif result is None and self.from_hit:  # not to the list below, which the search passed over
            self.call_after_refresh(self.action_overview)
        else:
            self.from_hit = False
            self._focus_now(self.query_one("#games", GameTable))

    def _open_edit(self) -> None:
        highlighted = self._highlighted()
        if highlighted is None:
            return
        from workbench_db import info_of

        info = info_of(self.game_info, highlighted[1].path)
        if info is not None and info.get("kind") == "no_game":
            self._set_status(tr("game.no_game"))
            return
        self._edit_path = highlighted[1].path  # in a planned merge not always in the opened folder
        self.push_form(EditScreen(highlighted[1].path.name, info), self._edit_closed)

    def _edit_closed(self, changed) -> None:
        """Back in the game view, saved or not."""
        if changed is not None:
            self._set_status(tr("game.edit.saved", count=len(changed)) if changed else tr("game.edit.unchanged"))
        self._open_info("game")

    def save_edit(self, screen: "EditScreen") -> None:
        """Saves the form; a wrong value is named and the form stays open."""
        from workbench_db import edit_game, load_game_info

        try:
            changed = edit_game(self.directory, getattr(self, "_edit_path", None) or screen.file_name,
                                screen.values())
        except (OSError, ValueError) as error:
            self.show_message("error", tr("game.edit.error_title"), str(error))
            return
        self.game_info = load_game_info(self.directory)
        self._redraw_keeping_place()
        screen.dismiss(changed)

    def action_toggle_no_game(self) -> None:
        """n: the selected files are no game (BIOS files, say), or games again."""
        from workbench_db import load_game_info, toggle_no_game

        if not self._list_shown():
            return
        rows = [key for key in self.selected_keys() if key in self.files]
        if not rows:
            return
        if not self._in_collection():
            self._set_status(tr("game.only_collection"))
            return
        names = [self.files[key][1].path for key in rows]  # their own folders: a planned merge has several
        no_game = toggle_no_game(self.directory, names)
        self.game_info = load_game_info(self.directory)
        self._redraw_keeping_place(fallback=rows[-1])
        self._set_status(tr("game.now_no_game" if no_game else "game.now_game", count=len(names)))

    def action_show_keys(self) -> None:
        """F1 and ?: all keys of the list or the overview; F1, ? or Esc close them again."""
        context = "overview" if self.overview_open() else "list"
        self.push_screen(KeysScreen(context, self.collection_root is not None))

    def check_action(self, action: str, parameters) -> bool | None:
        if self.keys_open():
            return False  # the key overview closes itself; nothing acts behind it
        # In the folder choice or the settings, a "d" or "x" must not act on the list behind them.
        locked = self.question_open() or self.deleting or self.folder_open() or self.settings_open()
        if action == "show_keys" and (locked or self._filter_focused()):
            return False  # in the filter "?" is a wildcard
        if action in _LIST_ACTIONS and locked:
            return False
        if action in ("focus_filter", "move_game") and self._filter_focused():
            # "/" typed in the field is a "/", Ctrl+F there selects the text, and Tab reaches
            # FilterInput, which leaves the field in the order the keys were typed.
            return False
        if action in ("quit", "escape") and self.deleting:  # Half a deletion must not be left behind unreported.
            return False
        return True

    async def action_quit(self) -> None:
        """q and Esc end the program; after changes by hand they ask first, as the window does."""
        if self.question_open():
            self.screen.action_answer_last()  # Ctrl+Q answers an open question like Esc.
        elif self.review is not None and self.review.unsaved_moves():
            self.ask("question", tr("window.discard_title"), tr("window.discard_close"),
                     then=lambda close: self.exit() if close else None)
        else:
            self.exit()

    # Helpers ----------------------------------------------------------------------------------

    def _folder_text(self) -> str:
        # Not the window's text: that names Ctrl+O, here the key is f.
        return folder_line(self.directory, self.collection_root, "tui.no_folder", short=True)

    def _set_status(self, text: str) -> None:
        self.query_one("#status", Static).update(text)


def run_tui(analyze, directory: Path | None, scope: str | None = None, config_file=None,
            ascii: bool | None = None, config_loader=None, practice: Path | None = None, colors: str = "auto") -> int:
    """Shows the terminal version and returns the program's exit code.

    ascii: True for --ascii; None finds out from the terminal and the locale (wants_ascii).
    colors: "16" or "256" for --colors; "auto" finds out as well (prepare_colors).
    """
    prepare_colors(colors)
    app = WorkbenchApp(analyze, directory, scope, config_file, config_loader=config_loader, practice=practice)
    app.ascii = wants_ascii() if ascii is None else ascii
    # The app has already asked the terminal how many colors it has (Rich's detection).
    app.colors16 = wants_16_colors(app.console.color_system)
    app.run()
    if app.had_errors:  # as in the window: a file could not be deleted
        return 1
    return app.return_code or 0
