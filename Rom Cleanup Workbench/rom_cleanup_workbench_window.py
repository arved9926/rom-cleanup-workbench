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

"""Analysis window: analyze a folder, review the result, reorder with x and k, and delete.

The rules are in the Review object from rom_cleanup_workbench.py. This module does not import
the program, because it would otherwise be loaded a second time when started as a script.
"""

from __future__ import annotations

import ctypes
import gc
import math
import os
import queue
import threading
import time
import sys
import tkinter as tk
from collections import OrderedDict
from pathlib import Path, PurePosixPath
from tkinter import font as tkfont
from tkinter import messagebox as _system_messagebox
from tkinter import ttk

import workbench_filter
import workbench_font
import workbench_search
import workbench_way
from workbench_games_page import PICTURES
from workbench_version import program_version
from translations import LANGUAGE_NAMES, current_language, tr
# The settings file, sizes and folders are shared with the terminal version.
from workbench_state import (  # noqa: F401  (SETTINGS_PATH belongs to this module's interface)
    SETTINGS_PATH,
    format_kb, load_confirmed_saves, load_hide_empty, load_last_collection, load_list_sort, load_overview_sort,
    save_hide_empty, save_last_collection, save_list_sort, save_overview_sort,
    known_repository_of, load_compact, save_compact, load_font_size, save_font_size, folder_line, load_menu_asked, save_menu_asked, scan_share,
    create_folder, folder_to_create, load_games_view, save_games_view,
)
from workbench_state import drives as _drives
from workbench_state import files_in
from workbench_state import subfolders as _subfolders

_BLACK = "#000000"
_WHITE = "#ffffff"
_DARK_GRAY = "#222222"
_GRAY = "#444444"
_LIGHT_GRAY = "#666666"
_SELECTED = "#0a4a8a"
_MOVED = "#5c4400"
_GREEN = "#1a7f37"
_RED = "#e5383b"
# The text of the file rows: kept files green, marked files red; light enough on black.
_KEEP_TEXT = "#3fb950"
_DOT_STYLE = "Dot.TCheckbutton"  # a switch that looks like the view choice: red dot when on
_MARKED_TEXT = "#ff6b6b"
_OVERVIEW_STYLE = "Overview.Treeview"  # the overview's table: the same room on both sides of every cell
_CELL_PADDING = 12
_HIGHLIGHT_STYLE = "Highlight.TLabel"
_HIGHLIGHT_FRAME_STYLE = "Highlight.TFrame"
_GOLDEN_STYLE = "Golden.TLabel"  # the title and status bar on the golden copy's page
_GOLDEN_FRAME_STYLE = "Golden.TFrame"
_GOLDEN_BAR_STYLE = "Golden.Horizontal.TProgressbar"  # the bar at the bottom on the golden copy's page, yellow
_DEVICES_STYLE = "Devices.TLabel"  # the same for the devices, in blue
_DEVICES_FRAME_STYLE = "Devices.TFrame"
_DEVICES_BAR_STYLE = "Devices.Horizontal.TProgressbar"
# The one button of a page for the next sensible step, in the color of where it leads (projekte.md, P6).
_PRIMARY = {workbench_way.COLLECTION: "Collection.TButton", workbench_way.GOLDEN: "Golden.TButton",
            workbench_way.DEVICES: "Devices.TButton"}
_APP_NAME = "Rom Cleanup Workbench"
_LINE_COLOR = "#888888"
_LOCKED_TEXT = "#b0b0b0"  # light grey: a game of the golden copy locked by hand (Merkliste 29)
_MANY_CHOICES = 8  # more check boxes below a question than this scroll
_CHANGED_TEXT = "#e3b341"  # yellow: a platform that changed since its last scan
_OUTDATED_TEXT = "#58a6ff"  # blue: a folder of the golden copy that is not up to date
_SIGN_LOOKS = {"network": (_KEEP_TEXT, "dot"), "drive": (_KEEP_TEXT, "dot"), "card": (_CHANGED_TEXT, "square"),
               "other": ("#ff8c1a", "square"), "offline": (_LINE_COLOR, "ring")}  # how a device is reached (294)
_STATION_COLORS = {workbench_way.COLLECTION: _KEEP_TEXT, workbench_way.GOLDEN: _CHANGED_TEXT,
                   workbench_way.DEVICES: _OUTDATED_TEXT}
# The list has no real dividing lines, so each line is a row of its own.
_LINE_TEXT = "─" * 400
_SEPARATOR_SUFFIX = "s"
_NOTHING_TO_DO_SCALE = 3
_BLINK_MS = 600
_FONT_FAMILY = workbench_font.FAMILY
_FONT_SIZE = 11
_MIN_FONT_SIZE = 8
_MAX_FONT_SIZE = 32
_MIN_WIDTH = 800  # Below this, the rows above and below the list overlap.
_MIN_HEIGHT = 400


def _shown_key(key: str) -> str:
    """A folder key as the overview shows it: "+Backup|A2600" as "Backup: A2600" (Merkliste 77)."""
    from workbench_db import shown_key

    return shown_key(key)


def _hidden_taskbar_top() -> int | None:
    """Where a Windows taskbar that hides itself at the bottom edge begins when it shows (screen
    coordinates); None for any other taskbar or system. A maximized window then reaches the screen's
    bottom edge, and the taskbar slides over the lowest row."""
    try:
        class _AppBarData(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint32), ("hWnd", ctypes.c_void_p), ("uCallbackMessage", ctypes.c_uint),
                        ("uEdge", ctypes.c_uint), ("rc", ctypes.c_long * 4), ("lParam", ctypes.c_ssize_t)]

        data = _AppBarData()
        data.cbSize = ctypes.sizeof(data)
        shell = ctypes.windll.shell32
        if not shell.SHAppBarMessage(4, ctypes.byref(data)) & 1:  # ABM_GETSTATE: ABS_AUTOHIDE
            return None
        if not shell.SHAppBarMessage(5, ctypes.byref(data)) or data.uEdge != 3:  # ABM_GETTASKBARPOS, bottom
            return None
        # The taskbar answers in pixels of the screen; a window without DPI awareness (as Tk's) counts
        # in scaled ones: at 175 %, 2160 pixels are 1234.
        user = ctypes.windll.user32
        screen = user.GetDC(None)
        try:
            pixels = ctypes.windll.gdi32.GetDeviceCaps(screen, 117)  # DESKTOPVERTRES
        finally:
            user.ReleaseDC(None, screen)
        scaled = user.GetSystemMetrics(1)  # SM_CYSCREEN
        return round(data.rc[1] * scaled / pixels) if pixels > 0 else int(data.rc[1])
    except (AttributeError, OSError):
        return None
_FILTER_MIN_CHARS = 16
_LONG_QUESTION_LINES = 12  # from this many lines on, a question's text scrolls
_CELL_GAP = "  "  # Treeview cells have no padding: Keeps the right-aligned size away from the note.
_SEARCH_DELAY_MS = 200  # Rebuilding a long list on every keystroke would make typing sluggish.


def _call_analyze(analyze, directory, progress, rescan: bool, full: bool = False):
    """Passes rescan and full only to an analysis that knows them (tests hand in simpler ones)."""
    import inspect

    try:
        parameters = inspect.signature(analyze).parameters
    except (TypeError, ValueError):
        parameters = {}
    options = {name: value for name, value in (("rescan", rescan), ("full", full)) if name in parameters}
    return analyze(directory, progress, **options)


class FolderPanel:
    """Chooses a folder in place of the file list, instead of the Windows folder dialog.

    The Windows dialog labels its buttons in the language of Windows; this one speaks the program's language.
    """

    _PLACEHOLDER = "…"

    def __init__(self, window: "ReviewWindow", start: Path | None, on_chosen=None, on_close=None, files=(),
                 title: str | None = None, hint: str | None = None):
        """title and hint say which folder is meant (Merkliste 328)."""
        self.window = window
        self.files = files  # suffixes: a file with one of them is chosen, no folder
        # A form's own choice (Merkliste 112) hands the folder to on_chosen and closes with on_close; without them
        # the window opens the folder.
        self.on_chosen, self.on_close = on_chosen, on_close
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(3, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        ttk.Button(heading, text=tr("settings.cancel"), command=self.close).pack(side="right")
        self.title = title or tr("dat.choose_title" if files else "window.choose_folder")
        ttk.Button(heading, text=tr("dat.choose_file" if files else "folder.select"),
                   command=self.choose).pack(side="right", padx=8)
        if not files:
            ttk.Button(heading, text=tr("folder.new"), command=self.new_folder).pack(side="right")
        ttk.Label(heading, text=self.title, font=window.bold_font).pack(side="left")

        ttk.Label(frame, text=tr("folder.path")).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=(0, 8))
        self.path = tk.StringVar(frame)
        self.entry = ttk.Entry(frame, textvariable=self.path)
        self.entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        self.entry.bind("<Return>", lambda _event: self.choose())

        self.tree = ttk.Treeview(frame, show="tree", selectmode="browse")
        self.tree.grid(row=3, column=0, columnspan=2, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=3, column=2, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<<TreeviewOpen>>", lambda _event: self._load(self.tree.focus()))
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._show_selection())
        self.tree.bind("<Return>", lambda _event: self.choose())
        self.tree.bind("<Double-Button-1>", self._choose_clicked)
        about = hint + "\n" if hint else ""
        hint = ttk.Label(frame, text=about + tr("dat.choose_hint" if files else "folder.hint"), justify="left")
        hint.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 8))  # above the list, where one begins
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=max(event.width, 1)))

        # Where text is typed, the window's keys must not fire: An "x" in a path marks nothing.
        for widget in (self.entry, self.tree):
            widget.bindtags((str(widget), widget.winfo_class(), "all"))
            widget.bind("<Escape>", lambda _event: self.close())
            window.bind_zoom(widget)
        window.bind_zoom(self.tree)

        self.paths: dict[str, Path] = {}
        for drive in _drives():
            self._insert("", drive, str(drive))
        self.reveal(start if start is not None and start.is_dir() else Path.home())
        self.tree.focus_set()

    @staticmethod
    def _key(path: Path) -> str:
        return os.path.normcase(os.path.abspath(path))

    def _insert(self, parent: str, path: Path, text: str) -> str:
        key = self._key(path)
        if self.tree.exists(key):
            return key
        self.paths[key] = path
        self.tree.insert(parent, "end", key, text=text)
        # A placeholder, so that the folder shows the open arrow; it is replaced when the folder opens.
        self.tree.insert(key, "end", key + self._PLACEHOLDER, text=self._PLACEHOLDER)
        return key

    def _load(self, key: str) -> None:
        """Reads the subfolders only when a folder opens, so that large drives cost nothing."""
        placeholder = key + self._PLACEHOLDER
        if not key or not self.tree.exists(placeholder):
            return
        self.tree.delete(placeholder)
        for folder in _subfolders(self.paths[key]):
            self._insert(key, folder, folder.name)
        for file in files_in(self.paths[key], self.files) if self.files else ():
            name = self._key(file)
            self.paths[name] = file
            self.tree.insert(key, "end", name, text=file.name)

    def reveal(self, path: Path) -> None:
        """Opens the tree down to path and selects it, as far as the folders exist."""
        path = Path(os.path.abspath(path))
        chain = [path, *path.parents]
        key = ""
        for folder in reversed(chain):
            candidate = self._key(folder)
            if not self.tree.exists(candidate):
                if key:
                    self._load(key)
                if not self.tree.exists(candidate):
                    break
            key = candidate
            self.tree.item(key, open=True)
            self._load(key)
        if key:
            self.tree.selection_set(key)
            self.tree.focus(key)
            self.tree.see(key)
            self.path.set(str(self.paths[key]))  # At once: Tk delivers the selection event only later.

    def _show_selection(self) -> None:
        selection = self.tree.selection()
        if selection and selection[0] in self.paths:
            self.path.set(str(self.paths[selection[0]]))

    def _choose_clicked(self, event) -> str | None:
        """A double click chooses the folder; on the arrow it only opens or closes it, as before."""
        key = self.tree.identify_row(event.y)
        if not key or key not in self.paths or "indicator" in self.tree.identify_element(event.x, event.y):
            return None
        self.tree.selection_set(key)
        self.tree.focus(key)
        self.path.set(str(self.paths[key]))
        if self.files and self.paths[key].is_dir():
            return None  # it only opens or closes
        return self.choose()  # "break": the tree does not open the folder as well

    def choose(self) -> str:
        text = self.path.get().strip().strip('"')
        folder = Path(text) if text else None
        if self.files:
            if folder is None or not folder.is_file():
                messagebox.showinfo(self.title, tr("dat.not_a_file", path=text), parent=self.window.root)
            else:
                self.on_chosen(folder)
            return "break"
        if folder is None or not folder.is_dir():
            wanted = folder_to_create(text)
            if wanted is None:
                messagebox.showerror(tr("window.choose_folder"), tr("error.directory_not_found", directory=text),
                                     parent=self.window.root)
                return "break"
            if not messagebox.askyesno(tr("window.choose_folder"), tr("folder.create", folder=wanted),
                                       parent=self.window.root) or not self._create(wanted):
                return "break"
        if self.on_chosen is not None:
            self.on_chosen(folder)
        else:
            self.window.folder_chosen(folder)
        return "break"

    def _create(self, folder: Path) -> bool:
        problem = create_folder(folder)
        if problem:
            messagebox.showerror(tr("window.choose_folder"), problem, parent=self.window.root)
        return problem is None

    def new_folder(self) -> None:
        """A new folder in the one shown; it is chosen then (Merkliste 229)."""
        parent = Path(self.path.get().strip().strip('"') or ".")
        if not parent.is_absolute() or not parent.is_dir():
            messagebox.showerror(tr("window.choose_folder"),
                                 tr("error.directory_not_found", directory=self.path.get()), parent=self.window.root)
            return
        ok, name = self.window.ask("question", tr("folder.new").rstrip("."), tr("folder.new_prompt", folder=parent),
                                   (("dialog.ok", True), ("settings.cancel", False)), True, text="")
        if not ok or not (name or "").strip():
            return
        folder = folder_to_create(name, parent)
        if folder is None:
            messagebox.showerror(tr("window.choose_folder"), tr("rename.invalid", new=name.strip()), parent=self.window.root)
        elif self._create(folder):
            self.reveal(parent)
            self._insert(self._key(parent), folder, folder.name)
            self.reveal(folder)
            self.tree.focus_set()

    def focus(self) -> None:
        self.tree.focus_set()

    def close(self) -> str:
        if self.on_close is not None:
            self.on_close()
        else:
            self.window.close_folder_panel()
        return "break"


class SetupPanel:
    """The first page (Merkliste 328): the collection, the place of its game repository and its name, all on one
    page and each with an explanation. What it says about the folders comes from workbench_setup."""

    _WAIT = 400  # milliseconds after the last typed letter, before the folder is looked at

    def __init__(self, window: "ReviewWindow", roms: Path | None = None, start: Path | None = None,
                 note: str = ""):
        """start: where the choice of the collection begins (the tutorial's folder); note: a line of the tutorial."""
        import workbench_setup

        self.window, self.setup = window, workbench_setup
        self.start = start
        self.choosing = None  # the folder choice in place of this page
        self._job = None
        self._proposed = ("", "")  # the place and the name filled in; what the user typed stays
        self._proposed_for = None  # the collection they belong to
        self.checked = {"roms": workbench_setup.Checked(workbench_setup.EMPTY),
                        "place": workbench_setup.Checked(workbench_setup.EMPTY)}
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        heading = ttk.Frame(frame)
        heading.pack(fill="x", pady=(0, 8))
        ttk.Button(heading, text=tr("settings.cancel"), command=self.close).pack(side="right")
        self.existing_button = ttk.Button(heading, text=tr("setup.existing"), command=self.choose_existing)
        self.existing_button.pack(side="right", padx=8)
        ttk.Label(heading, text=tr("setup.title"), font=window.bold_font).pack(side="left")
        bottom = ttk.Frame(frame)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.create_button = ttk.Button(bottom, text=tr("setup.create"), command=self.create)
        self.create_button.pack(side="left", anchor="n")
        self.next = ttk.Label(bottom, justify="left", foreground=_LOCKED_TEXT)
        self.next.pack(side="left", fill="x", expand=True, padx=(16, 0))
        self._wrap(self.next)
        area = _ScrollArea(frame)
        area.pack(fill="both", expand=True)
        inner = self.inner = area.inner
        inner.columnconfigure(0, weight=1)
        self._row = 0
        self._text(tr("setup.intro"), pady=(0, 16))
        if note:
            self._text(note, pady=(0, 16), foreground=_CHANGED_TEXT)
        self.values, self.entries, self.notes, self.open_buttons = {}, {}, {}, {}
        for name in ("roms", "place", "name"):
            self._field(name)
        area.watch()
        if roms is not None:
            self.values["roms"].set(str(roms))
        self.check()

    def _wrap(self, label) -> None:
        label.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width, 200)))

    def _text(self, text: str, pady=(0, 0), **options):
        label = ttk.Label(self.inner, text=text, justify="left", **options)
        label.grid(row=self._row, column=0, columnspan=2, sticky="ew", pady=pady)
        self._wrap(label)
        self._row += 1
        return label

    def _field(self, name: str) -> None:
        self._text(tr(f"setup.{name}"), font=self.window.bold_font)
        self._text(tr(f"setup.{name}_about"), pady=(2, 6), foreground=_LOCKED_TEXT)
        value = self.values[name] = tk.StringVar(self.frame)
        entry = self.entries[name] = ttk.Entry(self.inner, textvariable=value)
        # Without the window's bindtag: an x typed here is a letter, not a key of the list.
        entry.bindtags((str(entry), entry.winfo_class(), "all"))
        entry.bind("<Escape>", lambda _event: self.close())
        entry.bind("<Return>", lambda _event: self.create())
        entry.bind("<KP_Enter>", lambda _event: self.create())
        self.window.bind_zoom(entry)
        entry.grid(row=self._row, column=0, sticky="ew")
        if name != "name":
            ttk.Button(self.inner, text=tr("setup.choose"), command=lambda: self.choose(name)).grid(
                row=self._row, column=1, padx=(8, 0))
            self._row += 1
            note = self.notes[name] = self._text("", pady=(4, 0))
            button = self.open_buttons[name] = ttk.Button(self.inner, text=tr("setup.open_this"),
                                                          command=lambda: self.open_known(name))
            button.grid(row=self._row, column=0, sticky="w", pady=(4, 0))
            button.grid_remove()
            note.grid_configure(pady=(4, 0))
        self._row += 1
        self._text("", pady=(0, 0))  # a line of air
        value.trace_add("write", lambda *_event: self._typed(name))

    def _typed(self, name: str) -> None:
        """The folders are looked at a moment after the last letter: they may lie on a slow drive."""
        if name == "name":
            self._refresh()
            return
        if self._job is not None:
            self.frame.after_cancel(self._job)
        self._job = self.frame.after(self._WAIT, self.check)

    def _folder(self, name: str) -> str:
        return self.values[name].get().strip().strip('"').strip()

    def check(self) -> None:
        """Looks at both folders; a usable collection fills in the place and the name, unless they were typed."""
        if self._job is not None:
            self.frame.after_cancel(self._job)
        self._job = None
        roms = self.checked["roms"] = self.setup.check_roms(self._folder("roms"), self.window.settings_path)
        if roms.possible:
            place, name = self.setup.proposal(roms.folder)
            if roms.folder != self._proposed_for:  # only for another collection: an emptied field stays empty
                for field, text, before in (("place", str(place), self._proposed[0]),
                                            ("name", name, self._proposed[1])):
                    if self.values[field].get().strip() in ("", before):
                        self.values[field].set(text)
                self._proposed, self._proposed_for = (str(place), name), roms.folder
            if self._job is not None:  # set by the fields just filled in
                self.frame.after_cancel(self._job)
                self._job = None
        self.checked["place"] = self.setup.check_place(self._folder("place"), roms.folder if roms.possible else None)
        self._refresh()

    def _refresh(self) -> None:
        colors = {self.setup.GOOD: _KEEP_TEXT, self.setup.NOTE: _CHANGED_TEXT, self.setup.KNOWN: _CHANGED_TEXT,
                  self.setup.BAD: _MARKED_TEXT}
        for name, note in self.notes.items():
            checked = self.checked[name]
            note.configure(text=checked.text, foreground=colors.get(checked.state, _LINE_COLOR))
            button = self.open_buttons[name]
            button.grid() if checked.repository is not None else button.grid_remove()
        ready = self.ready()
        self.create_button.state(["!disabled"] if ready else ["disabled"])
        self.next.configure(text=tr("setup.after" if ready else "setup.missing"))

    def ready(self) -> bool:
        return all(checked.possible for checked in self.checked.values()) and bool(self.values["name"].get().strip())

    def focus(self) -> None:
        if self.choosing is not None:
            self.choosing.focus()
            return
        name = next((name for name in ("roms", "place") if not self.checked[name].possible), "name")
        self.entries[name].focus_set()
        self.entries[name].icursor("end")

    def _choose(self, start: Path | None, kind: str, chosen) -> None:
        """The folder choice in place of this page; its title says which folder is meant."""
        def back() -> None:
            panel.frame.destroy()
            self.choosing = None
            self.frame.pack(fill="both", expand=True)
            self.window.status.set(tr("setup.status"))
            self.focus()

        def taken(folder: Path) -> None:
            if chosen(folder) is not False:
                back()

        self.frame.pack_forget()
        panel = self.choosing = FolderPanel(self.window, start, on_chosen=taken, on_close=back,
                                            title=tr(f"setup.choose_{kind}"), hint=tr(f"setup.{kind}_hint"))
        panel.frame.pack(fill="both", expand=True)
        self.window.status.set(tr(f"setup.choose_{kind}"))
        panel.focus()

    def _start(self, name: str) -> Path | None:
        """The typed folder or the nearest one of it that exists."""
        text = self._folder(name)
        folder = Path(text) if text else None
        while folder is not None and not folder.is_dir():
            folder = folder.parent if folder.parent != folder else None
        return folder

    def choose(self, name: str) -> None:
        def chosen(folder: Path) -> None:
            self.values[name].set(str(folder))
            self.check()

        self._choose(self._start(name) or (self._start("roms") if name == "place" else self.start), name, chosen)

    def choose_existing(self) -> None:
        def chosen(folder: Path) -> bool:
            if not self.setup.is_openable(folder):
                messagebox.showinfo(tr("setup.choose_existing"), tr("setup.no_repository", folder=folder),
                                    parent=self.window.root)
                return False
            self.choosing.frame.destroy()
            self._open(folder)
            return False

        self._choose(self._start("place"), "existing", chosen)

    def open_known(self, name: str) -> None:
        repository = self.checked[name].repository
        if repository is not None:
            self._open(repository)

    def _open(self, folder: Path) -> None:
        self.window.close_folder_panel(overview=False)
        self.window.open_folder(folder)

    def create(self) -> str:
        self.check()  # as the folders are now
        if not self.ready():
            self.focus()
            return "break"
        roms, place, name = self.checked["roms"].folder, self.checked["place"].folder, self.values["name"].get()
        if self.window.create_repository(place, roms, name.strip()):
            return "break"
        self.check()  # it did not work: the page stays, with everything typed
        return "break"

    def close(self) -> str:
        if self.choosing is not None:
            self.choosing.close()
        else:
            self.window.close_folder_panel()
        return "break"


class DatPanel:
    """No-Intro's lists (P1) in place of the overview: read them, check the collection's files against them, and how
    many files of each platform are in them. The switch "Prefer verified files" and its preview belong here too."""

    def __init__(self, window: "ReviewWindow", rows):
        import workbench_dat

        self.window, self.dat, self.root = window, workbench_dat, window.collection_root
        self.stop = None  # the event that stops what runs
        self.choosing = None  # the choice of the file or the preview, in place of this page
        self.changed = False  # the overview behind reads its numbers anew
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(heading, text=tr("dat.title"), font=window.bold_font).pack(side="left")
        buttons = self.buttons = _FlowRow(heading)
        buttons.pack(side="left", fill="x", expand=True)
        self.stop_button = ttk.Button(buttons, text=tr("dat.stop"), command=self.stop_work)
        self.page_button = ttk.Button(buttons, text=tr("dat.open_page"), command=self.open_page)
        self.choose_button = ttk.Button(buttons, text=tr("dat.choose"), command=self.choose)
        self.check_button = ttk.Button(buttons, text=tr("dat.check"), command=self.check)
        self.preview_button = ttk.Button(buttons, text=tr("dat.preview"), command=self.preview)
        self.remove_button = ttk.Button(buttons, text=tr("dat.remove"), command=self.remove)
        self.back_button = ttk.Button(buttons, text=tr("dat.back"), command=window.close_dat)
        self.controls = [self.page_button, self.choose_button, self.check_button, self.preview_button,
                         self.remove_button, self.back_button]
        for widget in (self.page_button, self.choose_button, self.stop_button, self.check_button, self.preview_button,
                       self.remove_button, self.back_button):
            buttons.add(widget)
        buttons.show(self.stop_button, False)
        intro = ttk.Label(frame, text=tr("dat.intro", address=self.dat.ADDRESS), justify="left")
        intro.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        intro.bind("<Configure>", lambda event: intro.configure(wraplength=max(event.width, 1)))
        rule = ttk.Frame(frame)
        rule.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        rule.columnconfigure(1, weight=1)
        self.rule = tk.BooleanVar(window.root, self.dat.is_rule_on(self.root))
        self.rule_box = ttk.Checkbutton(rule, text=tr("dat.rule"), variable=self.rule, command=self.switch_rule,
                                        style=_DOT_STYLE)
        self.rule_box.grid(row=0, column=0, sticky="nw")
        self.controls.append(self.rule_box)
        hint = ttk.Label(rule, text=tr("dat.rule_hint"), foreground=_LINE_COLOR, justify="left")
        hint.grid(row=0, column=1, sticky="ew", padx=(16, 0))
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=max(event.width, 1)))
        tree = self.tree = ttk.Treeview(frame, columns=self.dat.COLUMNS, selectmode="browse")
        tree.heading("#0", text=tr("dat.column.platform"), anchor="w")
        for column in self.dat.COLUMNS:
            anchor = "e" if column in self.dat.NUMBERS else "w"
            tree.heading(column, text=(_CELL_GAP if column == "list" else "") + tr(f"dat.column.{column}"), anchor=anchor)
            tree.column(column, anchor=anchor, stretch=column == "list")
        tree.heading("verified", image=window.check_mark())
        tree.tag_configure("without", foreground=_LINE_COLOR)
        tree.grid(row=3, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=3, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        window.bind_zoom(tree)
        tree.bindtags((str(tree), tree.winfo_class(), str(window.root), "all"))
        tree.bind("<<TreeviewSelect>>", lambda _event: self._refresh())
        frame.bind("<Destroy>", lambda event: self.stop is not None and self.stop.set(), add="+")
        self.set_rows(rows)

    def set_rows(self, rows) -> None:
        """The platforms with their numbers; the chosen one stays."""
        chosen = self.selected()
        self.rows = {row.folder: row for row in rows}
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", row.folder, text=row.name, values=self._cells(row),
                             tags=() if row.lists else ("without",))
        self.fit_columns()
        first = chosen.folder if chosen is not None and chosen.folder in self.rows else next(iter(self.rows), None)
        if first is not None:
            self.tree.selection_set(first)
            self.tree.focus(first)
            self.tree.see(first)
        self._refresh()

    def _cells(self, row) -> list[str]:
        *numbers, lists = self.dat.cells(row, _count)
        return [*numbers, _CELL_GAP + lists]

    def fit_columns(self) -> None:
        font = tkfont.nametofont("TkDefaultFont")
        mark = self.window.check_mark()
        self.tree.heading("verified", image=mark)
        cells = [self._cells(row) for row in self.rows.values()]
        names = [tr("dat.column.platform"), *(row.name for row in self.rows.values())]
        self.tree.column("#0", width=max(map(font.measure, names)) + 48, stretch=False)
        for index, column in enumerate(self.dat.COLUMNS):
            width = max(font.measure(text) for text in [tr(f"dat.column.{column}"), *(line[index] for line in cells)])
            width += mark.width() if column == "verified" else 0
            self.tree.column(column, width=width + 24, minwidth=120 if column == "list" else width + 24)

    def selected(self):
        chosen = self.tree.selection()
        return self.rows.get(chosen[0]) if chosen and hasattr(self, "rows") else None

    @property
    def has_lists(self) -> bool:
        return any(row.lists for row in self.rows.values())

    def _refresh(self) -> None:
        busy = self.stop is not None
        row = self.selected()
        for widget in self.controls:
            free = not busy and not (widget is self.remove_button and not (row is not None and row.lists)) \
                and not (widget is self.preview_button and not self.has_lists)
            widget.state(["!disabled"] if free else ["disabled"])
        self.buttons.show(self.stop_button, busy)  # in the place of Check
        self.buttons.show(self.check_button, not busy)

    def open_page(self) -> None:
        if not self.dat.open_address():
            messagebox.showinfo(tr("dat.title"), tr("dat.no_browser", address=self.dat.ADDRESS), parent=self.window.root)

    def choose(self) -> None:
        """The program's own choice, in place of this page: folders and the files that may be lists."""
        if self.stop is not None or self.choosing is not None:
            return

        def chosen(path: Path) -> None:
            self._back()
            self.read(path)

        self._show_instead(FolderPanel(self.window, self.dat.first_folder(), on_chosen=chosen, on_close=self._back,
                                       files=self.dat.FILES))

    def _show_instead(self, panel) -> None:
        self.frame.pack_forget()
        self.choosing = panel
        panel.frame.pack(fill="both", expand=True)
        panel.tree.focus_set()

    def _back(self) -> None:
        """From the choice of a file or the preview to this page."""
        self.choosing.frame.destroy()
        self.choosing = None
        self.frame.pack(fill="both", expand=True)
        self.window._refresh_locks()
        self.tree.focus_set()

    def switch_rule(self) -> None:
        self.dat.set_rule(self.root, self.rule.get())
        self.changed = True

    def preview(self) -> None:
        """What the lists change in the choice, before F12."""
        if self.stop is None and self.choosing is None and self.has_lists:
            self._run(lambda stop: self.dat.preview_work(self.root, self.window.config_loader, stop),
                      lambda found: self.show_preview(found) if not self.stopped else None, tr("dat.preview_wait"),
                      changes=False)

    def show_preview(self, found) -> None:
        self._show_instead(DatPreview(self.window, found, self.rule.get(), self._back))

    def _run(self, work, finished, banner: str, changes: bool = True) -> None:
        """work(stop) gives what runs in the background; afterwards the numbers are read anew. changes: it may
        change those of the overview too."""
        stop = self.stop = threading.Event()
        self.changed = self.changed or changes
        self.stop_button.state(["!disabled"])
        self._refresh()
        self.stop_button.focus_set()

        def done(outcome, error) -> None:
            self.stop, self.stopped = None, stop.is_set()
            if not self.frame.winfo_exists():
                return
            self.window.status.set("")
            self.set_rows(self.window._wait_for(lambda: self.dat.platform_counts(self.root)))
            self.tree.focus_set()
            if error is not None:
                messagebox.showerror(tr("dat.title"), error, parent=self.window.root)
            else:
                finished(outcome)

        self.window._in_background(work(stop), done, banner=banner)

    def stop_work(self) -> None:
        if self.stop is not None:
            self.stop.set()
            self.stop_button.state(["disabled"])
            self.window.status.set(tr("dat.stopping"))

    def read(self, path: Path, older: bool = False) -> None:
        def finished(outcome) -> None:
            text = outcome.message()
            if outcome.older and not outcome.stopped:
                if messagebox.askyesno(tr("dat.title"), text + "\n\n" + tr("dat.import_older"), parent=self.window.root):
                    self.read(path, older=True)
                    return
                text = ""
            if outcome.taken and not outcome.stopped and self.has_lists:
                self.check(text)
            elif text:
                messagebox.showinfo(tr("dat.title"), text, parent=self.window.root)

        self._run(lambda stop: self.dat.import_work(self.root, path, stop, older), finished, tr("dat.reading"))

    def check(self, before: str = "") -> None:
        """Asks, then checks what has no result yet: all platforms or the chosen one. before: what was just read."""
        if self.stop is not None:
            return
        if not self.has_lists:
            messagebox.showinfo(tr("dat.title"), tr("dat.no_lists" if self.rows else "dat.no_platforms"),
                                parent=self.window.root)
            return
        plan = self.window._wait_for(lambda: self.dat.check_plan(self.root))
        row = self.selected()
        text, buttons = self.dat.check_question(plan, row, before)
        if not buttons:
            messagebox.showinfo(tr("dat.title"), text, parent=self.window.root)
            return
        answer = self.window.ask("question", tr("dat.title"), text, buttons, "all" if plan.tasks else None)
        if answer is not None:
            chosen = self.window._wait_for(lambda: self.dat.chosen_plan(plan, row, answer))
            self._run(lambda stop: self.dat.check_work(chosen, stop, self.window.config_loader), self._checked,
                      tr("dat.patience"))

    def _checked(self, outcome) -> None:
        if not outcome.preview:
            messagebox.showinfo(tr("dat.title"), outcome.message(), parent=self.window.root)
        elif self.window.ask("info", tr("dat.title"), outcome.message(),
                             (("dat.preview", "preview"), ("dialog.ok", None)), None) == "preview":
            self.show_preview(outcome.preview)

    def remove(self) -> None:
        row = self.selected()
        if self.stop is not None or row is None or not row.lists:
            return
        answer = self.window.ask("warning", tr("dat.title"), tr("dat.remove_question", names=", ".join(row.lists)),
                                 (("dat.remove_one", "one"), ("dat.remove_all", "all"), ("settings.cancel", None)), None)
        if answer is None:
            return
        names = row.lists if answer == "one" else None
        self.changed = True
        self.set_rows(self.window._wait_for(lambda: (self.dat.remove_lists(self.root, names),
                                                     self.dat.platform_counts(self.root))[1]))
        self.tree.focus_set()


class DatPreview:
    """What the lists change in the choice (P1), in place of their page: per game what goes and what stays. The names
    are long, so those of the chosen game stand below the table in full."""

    COLUMNS = ("game", "goes", "stays")

    def __init__(self, window: "ReviewWindow", found, on: bool, on_close):
        import workbench_dat

        self.window, self.close = window, on_close
        self.rows = workbench_dat.preview_rows(found)
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(heading, text=tr("dat.preview_title"), font=window.bold_font).pack(side="left")
        ttk.Button(heading, text=tr("dat.back"), command=on_close).pack(side="right")
        self.text = workbench_dat.preview_text(found, on)
        self._wrapped(ttk.Label(frame, text=self.text, justify="left")).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        tree = self.tree = ttk.Treeview(frame, columns=self.COLUMNS, selectmode="browse")
        font = tkfont.nametofont("TkDefaultFont")
        tree.heading("#0", text=tr("dat.column.platform"), anchor="w")
        platforms = [tr("dat.column.platform"), *{row[0] for row in self.rows}]
        tree.column("#0", width=max(map(font.measure, platforms)) + 48, stretch=False)
        for column in self.COLUMNS:
            tree.heading(column, text=tr(f"dat.preview_{column}"), anchor="w")
            tree.column(column, width=240, minwidth=100, anchor="w")
        for index, (platform, *cells) in enumerate(self.rows):
            tree.insert("", "end", str(index), text=platform, values=cells)
        tree.grid(row=2, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=2, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        window.bind_zoom(tree)
        tree.bindtags((str(tree), tree.winfo_class(), str(window.root), "all"))
        self.detail = self._wrapped(ttk.Label(frame, justify="left"))
        self.detail.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        tree.bind("<<TreeviewSelect>>", lambda _event: self._show_detail())
        if self.rows:
            tree.selection_set("0")
            tree.focus("0")

    @staticmethod
    def _wrapped(label):
        label.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width, 1)))
        return label

    def _show_detail(self) -> None:
        chosen = self.tree.selection()
        if chosen:
            _platform, _game, goes, stays = self.rows[int(chosen[0])]
            self.detail.configure(text=f"{tr('dat.preview_goes')}: {goes}\n{tr('dat.preview_stays')}: {stays}")


# Every open window under the name of its Tk root, so that a question finds the window it belongs to.
_WINDOWS: dict = {}


class _InWindowMessages:
    """Questions and messages inside the program window instead of Windows popups.

    Windows labels the buttons of its popups in its own language, whatever language the program speaks.
    The calls are the same as those of tkinter.messagebox, so the code and its tests stay as they are.
    """

    @staticmethod
    def _ask(kind, title, message, buttons, default, parent):
        window = _WINDOWS.get(str(parent))
        if window is None:  # No program window, for example a test of a single function.
            show = {"question": _system_messagebox.askyesno, "info": _system_messagebox.showinfo,
                    "warning": _system_messagebox.showwarning, "error": _system_messagebox.showerror}[kind]
            return show(title, message, parent=parent)
        return window.ask(kind, title, message, buttons, default)

    def askyesno(self, title, message, *, parent=None, default="yes", icon="question", **_options) -> bool:
        buttons = (("dialog.yes", True), ("dialog.no", False))
        return bool(self._ask("warning" if icon == "warning" else "question", title, message, buttons,
                              default == "yes", parent))

    def askchoices(self, title, message, choices, *, parent=None, **_options) -> tuple[bool, list[bool]]:
        """The cleanup's question: check boxes [(text, possible)] below the text, then Clean up or Cancel.
        Returns (clean up, [ticked])."""
        window = _WINDOWS.get(str(parent))
        if window is None:
            return False, [False] * len(choices)
        return window.ask("warning", title, message, (("cleanup.button", True), ("settings.cancel", False)), False,
                          choices=choices)

    def showinfo(self, title, message, *, parent=None, **_options) -> None:
        self._ask("info", title, message, (("dialog.ok", None),), None, parent)

    def showwarning(self, title, message, *, parent=None, **_options) -> None:
        self._ask("warning", title, message, (("dialog.ok", None),), None, parent)

    def showerror(self, title, message, *, parent=None, **_options) -> None:
        self._ask("error", title, message, (("dialog.ok", None),), None, parent)


messagebox = _InWindowMessages()


class _AnalysisReplaced(Exception):
    """A newer analysis has replaced this one."""


class _ScrollArea(ttk.Frame):
    """A form's fields in a part that scrolls (Merkliste 118): inner takes the fields. It is as high as the room
    there is, so that lists in it still grow; with less room than the fields need, a scroll bar appears. The
    mouse wheel scrolls it, except over a list or text that scrolls itself; a field that gets the focus (Tab)
    comes into view. watch() after the last field was made."""

    _SCROLL_THEMSELVES = ("Treeview", "Text", "Listbox", "TScrollbar")

    def __init__(self, parent):
        super().__init__(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, background=_BLACK, highlightthickness=0, borderwidth=0, yscrollincrement=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.inner = ttk.Frame(self.canvas)
        self._item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._job = None
        self.canvas.bind("<Configure>", self._changed)

    def watch(self) -> None:
        def descend(widget) -> None:
            widget.bind("<Configure>", self._changed, add="+")  # a line that wraps anew, another font size
            if widget.winfo_class() not in self._SCROLL_THEMSELVES:
                widget.bind("<MouseWheel>", self._wheel)
                if widget.tk.call("tk", "windowingsystem") == "x11":  # the wheel as buttons 4 and 5
                    widget.bind("<Button-4>", lambda _event: self._scroll(-1))
                    widget.bind("<Button-5>", lambda _event: self._scroll(1))
            widget.bind("<FocusIn>", lambda _event: self.see(widget), add="+")
            for child in widget.winfo_children():
                descend(child)

        descend(self.inner)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self._fit()

    def _changed(self, _event=None) -> None:
        if self._job is None:
            self._job = self.after_idle(self._fit)

    def _fit(self) -> None:
        self._job = None
        if not self.winfo_exists():
            return
        needed, room = self.inner.winfo_reqheight(), self.canvas.winfo_height()
        self.canvas.configure(width=self.inner.winfo_reqwidth(), height=needed)  # what it asks for, if there is room
        if self.canvas.winfo_width() <= 1:
            return  # not shown yet
        height = max(needed, room)
        self.canvas.itemconfigure(self._item, width=self.canvas.winfo_width(), height=height)
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), height))
        if needed > room:
            self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(8, 0))
        else:
            self.scrollbar.grid_remove()
            self.canvas.yview_moveto(0)

    def scrolls(self) -> bool:
        return bool(self.scrollbar.winfo_manager())

    def _scroll(self, steps: int) -> str:
        if self.scrolls():
            self.canvas.yview_scroll(steps * 3 * tkfont.nametofont("TkDefaultFont").metrics("linespace"), "units")
        return "break"  # a choice field would otherwise change its value under the wheel

    def _wheel(self, event) -> str:
        return self._scroll(-1 if event.delta > 0 else 1)

    def see(self, widget) -> None:
        """Scrolls just as far as needed to show widget."""
        if not self.scrolls():
            return
        top = widget.winfo_rooty() - self.inner.winfo_rooty()
        bottom, room = top + widget.winfo_height(), self.canvas.winfo_height()
        first = self.canvas.canvasy(0)
        if top < first or widget.winfo_height() > room:
            target = top
        elif bottom > first + room:
            target = bottom - room
        else:
            return
        self.canvas.yview_moveto(target / max(self.inner.winfo_height(), 1))


class SettingsPanel:
    """Edits language, region priority, delete keywords and ZIP or plain file in place of the file list.

    The list and everything that acts on it is locked meanwhile (see ReviewWindow._refresh_locks).
    """

    def __init__(self, window: "ReviewWindow"):
        from workbench_db import settings_for

        self.window = window
        # A platform of a collection may have settings of its own (stored in the database).
        self.root_folder, self.platform = window.settings_platform()
        # A broken file raises ValueError before anything opens.
        self.values, own = settings_for(window.config_file, self.root_folder, self.platform)
        self.own_before = own
        self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)
        heading = ttk.Frame(self.frame)  # stays; the fields below it scroll (Merkliste 118)
        self.area = _ScrollArea(self.frame)
        self.area.grid(row=1, column=0, sticky="nsew")
        frame = self.area.inner
        frame.columnconfigure(0, weight=1, uniform="half")
        frame.columnconfigure(1, weight=1, uniform="half")
        frame.rowconfigure(2, weight=1)
        self.own = tk.BooleanVar(frame, own)
        if self.platform is not None:
            scope = ttk.Frame(frame)
            scope.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 24))
            scope.columnconfigure(3, weight=1)
            ttk.Label(scope, text=tr("settings.scope_label")).grid(row=0, column=0, sticky="w", padx=(0, 16))
            self.scope_buttons = [
                ttk.Radiobutton(scope, text=text, variable=self.own, value=value, command=self._scope_changed)
                for text, value in ((tr("settings.scope_default"), False),
                                    (tr("settings.scope_own", platform=self.platform.upper()), True))
            ]
            for column, button in enumerate(self.scope_buttons, start=1):
                button.grid(row=0, column=column, sticky="w", padx=(0, 16))
            # What "own" means, in a line of its own below the two choices.
            scope_hint = ttk.Label(scope, text=tr("settings.scope_own_hint", platform=self.platform.upper()),
                                   foreground=_LIGHT_GRAY)
            scope_hint.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(4, 0))
            scope_hint.bind("<Configure>", lambda event: scope_hint.configure(wraplength=max(event.width, 1)))
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        # Save and Cancel at the top, so that they stay visible even in a low window.
        ttk.Button(heading, text=tr("settings.cancel"), command=self.close).pack(side="right")
        ttk.Button(heading, text=tr("settings.save"), command=lambda: window.save_settings(self)).pack(side="right", padx=8)
        ttk.Label(heading, text=tr("settings.title"), font=window.bold_font).pack(side="left", padx=(0, 16))
        from workbench_db import settings_location

        # Where the settings are saved, in a line of its own below: a long path must not hide behind the buttons.
        self.location_label = ttk.Label(heading, text=settings_location(window.config_file, self.root_folder, own),
                                        foreground=_LIGHT_GRAY)
        self.location_label.pack(side="bottom", fill="x", anchor="w", pady=(8, 0), before=heading.winfo_children()[0])
        self.location_label.bind("<Configure>", lambda event: self.location_label.configure(
            wraplength=max(event.width, 1)))

        # Two columns side by side, so that the region list keeps its height in a low window.
        left = ttk.Frame(frame)
        left.grid(row=2, column=0, sticky="nsew", padx=(0, 16))
        left.columnconfigure(2, weight=1)
        left.rowconfigure(5, weight=1)  # the list keeps its size; free space stays below
        # The delete keywords (delete_tags) first: they mark a file before the region priority decides.
        tags_label = ttk.Label(left, text=tr("settings.delete_keywords"))
        tags_label.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tags_label.bind("<Configure>", lambda event: tags_label.configure(wraplength=max(event.width, 1)))
        self.tags = tk.StringVar(frame, ", ".join(self.values["delete_tags"]))
        tags_entry = ttk.Entry(left, textvariable=self.tags)
        tags_entry.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 28))
        # Wraps like the labels on the right: the text names the keywords after none and is long.
        regions_label = ttk.Label(left, text=tr("settings.regions"))
        regions_label.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        regions_label.bind("<Configure>", lambda event: regions_label.configure(wraplength=max(event.width, 1)))
        self.regions_label = regions_label
        self.regions = tk.Listbox(
            left, height=max(4, min(8, len(self.values["region_priority"]) + 1)), width=24, activestyle="none", exportselection=False, font="TkDefaultFont",
            background=_DARK_GRAY, foreground=_WHITE, selectbackground=_SELECTED, selectforeground=_WHITE,
            highlightthickness=1, highlightbackground=_GRAY, highlightcolor=_LINE_COLOR, borderwidth=0,
        )
        self.regions.grid(row=3, column=0, sticky="nw")
        for region in self.values["region_priority"]:
            self.regions.insert("end", region)
        self.regions.bind("<Delete>", lambda _event: self.remove())
        buttons = ttk.Frame(left)
        buttons.grid(row=3, column=1, sticky="n", padx=(8, 0))
        for key, command in (("settings.up", lambda: self.move(-1)), ("settings.down", lambda: self.move(1)),
                             ("settings.remove", self.remove)):
            ttk.Button(buttons, text=tr(key), command=command).pack(fill="x", pady=(0, 4))
        self.new_region = tk.StringVar(frame)
        new_entry = ttk.Entry(left, textvariable=self.new_region, width=24)
        new_entry.grid(row=4, column=0, sticky="nw", pady=(12, 0))
        new_entry.bind("<Return>", lambda _event: self.add())
        ttk.Button(left, text=tr("settings.add"), command=self.add).grid(row=4, column=1, sticky="nw", padx=(8, 0), pady=(12, 0))

        right = ttk.Frame(frame)
        right.grid(row=2, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(9, weight=1)  # free space below everything, so that nothing drifts apart
        ttk.Label(right, text=tr("settings.language")).grid(row=0, column=0, sticky="w", pady=(0, 8))
        name = LANGUAGE_NAMES.get(self.values["language"], LANGUAGE_NAMES[current_language()])
        self.language = tk.StringVar(frame, name)
        language_box = ttk.Combobox(
            right, textvariable=self.language, values=list(LANGUAGE_NAMES.values()), state="readonly", width=16,
        )
        language_box.grid(row=1, column=0, sticky="w")
        hint = ttk.Label(right, text=tr("settings.language_hint"))
        hint.grid(row=2, column=0, sticky="ew", pady=(8, 28))
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=max(event.width, 1)))
        # prefer_zip: which of the two remains when a game exists as a plain file and as a ZIP file.
        prefer_label = ttk.Label(right, text=tr("settings.prefer"))
        prefer_label.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        prefer_label.bind("<Configure>", lambda event: prefer_label.configure(wraplength=max(event.width, 1)))
        self.prefer_zip = tk.BooleanVar(frame, bool(self.values["prefer_zip"]))
        self.prefer_buttons = [
            ttk.Radiobutton(right, text=tr(key), variable=self.prefer_zip, value=value)
            for key, value in (("settings.prefer_plain", False), ("settings.prefer_zip", True))
        ]
        for row, button in enumerate(self.prefer_buttons, start=4):
            button.grid(row=row, column=0, sticky="w", pady=(0, 6))
        # prefer_played: do favorites and played games (gamelist.xml) override the priority, or only get a note?
        played_label = ttk.Label(right, text=tr("settings.played"))
        played_label.grid(row=6, column=0, sticky="ew", pady=(22, 8))
        played_label.bind("<Configure>", lambda event: played_label.configure(wraplength=max(event.width, 1)))
        self.prefer_played = tk.BooleanVar(frame, bool(self.values["prefer_played"]))
        self.played_buttons = [
            ttk.Radiobutton(right, text=tr(key), variable=self.prefer_played, value=value)
            for key, value in (("settings.played_keep", True), ("settings.played_note", False))
        ]
        for row, button in enumerate(self.played_buttons, start=7):
            button.grid(row=row, column=0, sticky="w", pady=(0, 6))

        ttk.Button(right, text="ScreenScraper...", command=window.open_screenscraper).grid(
            row=9, column=0, sticky="nw", pady=(22, 0))

        # Where text is typed, the window's keys must not fire: An "x" in a region name marks nothing.
        for widget in (language_box, self.regions, new_entry, tags_entry):
            widget.bindtags((str(widget), widget.winfo_class(), "all"))
            widget.bind("<Escape>", lambda _event: self.close())
            window.bind_zoom(widget)
        self.regions.bind("<Control-e>", lambda _event: self.close())
        self.area.watch()
        new_entry.focus_set()

    def language_code(self) -> str:
        chosen = self.language.get()
        return next((code for code, name in LANGUAGE_NAMES.items() if name == chosen), current_language())

    def region_list(self) -> list[str]:
        return list(self.regions.get(0, "end"))

    def tag_list(self) -> list[str]:
        return [tag.strip() for tag in self.tags.get().split(",") if tag.strip()]

    def prefers_zip(self) -> bool:
        return bool(self.prefer_zip.get())

    def prefers_played(self) -> bool:
        return bool(self.prefer_played.get())

    def _scope_changed(self) -> None:
        """Default or own: the fields show the values of that choice (own starts from the default)."""
        from workbench_db import settings_for

        from workbench_db import settings_location

        values, _own = settings_for(self.window.config_file, self.root_folder, self.platform, own=self.own.get())
        self.location_label.configure(text=settings_location(self.window.config_file, self.root_folder, self.own.get()))
        self.window.root.after_idle(self.window._grow_to_fit)  # the longer line may wrap
        self.regions.delete(0, "end")
        for region in values["region_priority"]:
            self.regions.insert("end", region)
        self.tags.set(", ".join(values["delete_tags"]))
        self.prefer_zip.set(bool(values["prefer_zip"]))
        self.prefer_played.set(bool(values["prefer_played"]))

    def _select(self, index: int) -> None:
        self.regions.selection_clear(0, "end")
        if self.regions.size():
            index = max(0, min(index, self.regions.size() - 1))
            self.regions.selection_set(index)
            self.regions.see(index)

    def move(self, step: int) -> None:
        selection = self.regions.curselection()
        if not selection:
            return
        index = selection[0]
        target = index + step
        if 0 <= target < self.regions.size():
            region = self.regions.get(index)
            self.regions.delete(index)
            self.regions.insert(target, region)
            self._select(target)

    def remove(self) -> None:
        selection = self.regions.curselection()
        if selection:
            self.regions.delete(selection[0])
            self._select(selection[0])

    def add(self) -> None:
        region = self.new_region.get().strip()
        if not region:
            return
        existing = [index for index, other in enumerate(self.region_list()) if other.casefold() == region.casefold()]
        if existing:
            self._select(existing[0])  # Already in the list: show it instead of adding it twice.
        else:
            self.regions.insert("end", region)
            self._select(self.regions.size() - 1)
        self.new_region.set("")

    def close(self) -> str:
        """Returns to the file list without saving."""
        self.window.close_settings()
        return "break"


class ScreenScraperPanel:
    """The account at ScreenScraper, what it may fill and the language of the descriptions (Merkliste 163). Lies on
    top of the settings or the golden copy's page like a question: until it closes, everything else is locked."""

    def __init__(self, window: "ReviewWindow", note: str | None = None):
        from workbench_scrape import FIELDS, MEDIA
        from workbench_picture import can_look, there
        from workbench_scrape_run import load_account, load_check, load_choice, shown_name

        self.window = window
        self.saved = load_account(window.settings_path)
        wanted, language = load_choice(window.settings_path)
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        self.answer = tk.IntVar(window.root, -1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        ttk.Button(heading, text=tr("settings.cancel"), command=lambda: self.answer.set(0)).pack(side="right")
        ttk.Button(heading, text=tr("settings.save"), command=self.save).pack(side="right", padx=8)
        ttk.Label(heading, text="ScreenScraper", font=window.bold_font).pack(side="left")
        area = _ScrollArea(frame)
        area.grid(row=1, column=0, sticky="nsew")
        inner = area.inner
        inner.columnconfigure(0, weight=1)

        def text(value: str, pady, **options):
            label = ttk.Label(inner, text=value, **options)
            label.grid(column=0, sticky="ew", pady=pady)
            label.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width, 1)))
            return label

        if note:
            text(note, (0, 20), foreground=_CHANGED_TEXT)
        text(tr("scrape.account_heading"), (0, 12), font=window.bold_font)
        self.name = tk.StringVar(frame, self.saved.name if self.saved else "")
        self.password = tk.StringVar(frame)
        fields = []
        for key, variable, shown in (("scrape.user", self.name, ""), ("scrape.password", self.password, "\u2022")):
            text(tr(key), (0, 4))
            field = ttk.Entry(inner, textvariable=variable, width=32, show=shown)
            field.grid(column=0, sticky="w", pady=(0, 12))
            fields.append(field)
        if self.saved:
            text(tr("scrape.password_kept"), (0, 4), foreground=_LIGHT_GRAY)
        text(tr("scrape.password_place"), (0, 12), foreground=_LIGHT_GRAY)
        ttk.Button(inner, text=tr("scrape.check"), command=self.check).grid(column=0, sticky="w")
        self.result = text("", (8, 20))
        text(tr("scrape.wanted"), (0, 8), font=window.bold_font)
        boxes = ttk.Frame(inner)
        boxes.grid(column=0, sticky="w", pady=(0, 20))
        self.wanted = {}
        for column, names in enumerate((FIELDS, MEDIA)):
            for row, name in enumerate(names):
                self.wanted[name] = tk.BooleanVar(frame, name in wanted)
                ttk.Checkbutton(boxes, text=shown_name(name), variable=self.wanted[name]).grid(
                    row=row, column=column, sticky="w", padx=(0, 40), pady=2)
        self.check_pictures = tk.BooleanVar(frame, load_check(window.settings_path))
        if there():
            ttk.Checkbutton(inner, text=tr("scrape.check_pictures"), variable=self.check_pictures,
                            state="normal" if can_look() else "disabled").grid(column=0, sticky="w")
            text(tr("scrape.check_note"), (4, 20), foreground=_LIGHT_GRAY)
        text(tr("scrape.language"), (0, 8))
        self.languages = {tr("scrape.language_program"): None, **{name: code for code, name in LANGUAGE_NAMES.items()}}
        self.language = tk.StringVar(frame, next(name for name, code in self.languages.items() if code == language))
        box = ttk.Combobox(inner, textvariable=self.language, values=list(self.languages), state="readonly", width=24)
        box.grid(column=0, sticky="w", pady=(0, 8))
        self.discarded = None
        if window.collection_root is not None:
            text(tr("scrape.discard.heading"), (20, 8), font=window.bold_font)
            ttk.Button(inner, text=tr("scrape.discard.button"), command=self.discard).grid(column=0, sticky="w")
            self.discarded = text("", (8, 8))
        for widget in (*fields, box):  # an x typed here is a letter, not a key of the list
            widget.bindtags((str(widget), widget.winfo_class(), "all"))
            widget.bind("<Escape>", lambda _event: self.answer.set(0) or "break")
            window.bind_zoom(widget)
        for field in fields:
            field.bind("<Return>", lambda _event: self.save() or "break")
        area.watch()
        self.first = fields[0]

    def account(self):
        """What the fields say; an empty password is the one saved, as long as the name is the same."""
        from workbench_screenscraper import Login

        name, password = self.name.get().strip(), self.password.get()
        if not password and self.saved is not None and name.casefold() == self.saved.name.casefold():
            password = self.saved.password
        return Login(name, password) if name and password else None

    def check(self) -> None:
        from workbench_scrape_run import developer_login, error_text, free_today
        from workbench_screenscraper import Client, ScreenScraperError

        account, developer = self.account(), developer_login()
        if account is None or developer is None:
            self._show(tr("scrape.incomplete" if account is None else "scrape.no_access"), False)
            return
        self._show(tr("scrape.connecting"), True)
        self.window.root.update_idletasks()
        try:
            limits = self.window._wait_for(Client(developer, account, timeout=20).account)
        except ScreenScraperError as error:
            self._show(error_text(error.kind), False)
            return
        lines = [tr("scrape.checked")]
        if limits.per_day is not None:
            lines.append(tr("scrape.free", free=_count(free_today(limits)), limit=_count(limits.per_day)))
        self._show(" ".join(lines), True)

    def discard(self) -> None:
        self.discarded.configure(text=self.window.discard_scraped() or "", foreground=_KEEP_TEXT)

    def _show(self, text: str, good: bool) -> None:
        self.result.configure(text=text, foreground=_KEEP_TEXT if good else _CHANGED_TEXT)

    def save(self) -> None:
        from workbench_scrape_run import save_account, save_choice

        account = self.account()
        if account is None and (self.name.get().strip() or self.password.get()):
            self._show(tr("scrape.incomplete"), False)
            return
        try:
            save_account(self.window.settings_path, account)  # both fields emptied: forgets the account
            save_choice(self.window.settings_path, [name for name, tick in self.wanted.items() if tick.get()],
                        self.languages[self.language.get()], self.check_pictures.get())
        except OSError as error:
            self._show(str(error), False)
            return
        self.answer.set(1)


class ScreenScraperSearch:
    """Games of ScreenScraper by name, to pick the right one for a game (Merkliste 163). Lies on top of the game's
    view like a question; answer 1: something was filled (gift)."""

    _COLUMNS = ("year", "publisher", "players")

    def __init__(self, window: "ReviewWindow", client, one, stop: threading.Event):
        from workbench_scrape_run import search_text, shown_name

        self.window, self.client, self.one, self.stop = window, client, one, stop
        self.gift, self.hits = None, []
        self.refused = None  # what ScreenScraper said when it did not accept the account
        self.answer = tk.IntVar(window.root, -1)
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=3)
        frame.rowconfigure(5, weight=2)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Button(heading, text=tr("settings.cancel"), command=lambda: self.answer.set(0)).pack(side="right")
        self.take_button = ttk.Button(heading, text=tr("scrape.search.take"), command=self.take)
        self.take_button.pack(side="right", padx=8)
        ttk.Label(heading, text=tr("scrape.search.title", name=PurePosixPath(one.rom).name),
                  font=window.bold_font).pack(side="left")
        lacks = tr("scrape.search.lacks", names=", ".join(map(shown_name, one.gaps)))
        ttk.Label(frame, text=lacks, foreground=_LIGHT_GRAY).grid(row=1, column=0, columnspan=2, sticky="w")
        row = ttk.Frame(frame)
        row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 4))
        self.text = tk.StringVar(frame, search_text(one))
        field = self.first = ttk.Entry(row, textvariable=self.text, width=48)
        field.pack(side="left")
        self.search_button = ttk.Button(row, text=tr("scrape.search.search"), command=self.search)
        self.search_button.pack(side="left", padx=8)
        self.result = ttk.Label(frame, text="")
        self.result.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 8))
        tree = self.tree = ttk.Treeview(frame, columns=self._COLUMNS, selectmode="browse", height=6)
        tree.heading("#0", text=tr("game.field.name"), anchor="w")
        for column, key in zip(self._COLUMNS, ("scrape.search.year", "game.field.publisher", "game.field.players")):
            tree.heading(column, text=tr(key), anchor="w")
        font = tkfont.nametofont("TkDefaultFont")
        tree.column("#0", width=font.measure("M" * 30), stretch=True)
        for column, sample in (("year", "19990"), ("publisher", "M" * 18), ("players", "M" * 8)):
            tree.column(column, width=max(font.measure(sample), font.measure(tree.heading(column, "text"))) + 24,
                        stretch=False)
        tree.grid(row=4, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=4, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        details = self.details = tk.Text(frame, wrap="word", background=_BLACK, foreground=_WHITE, borderwidth=0,
                                         highlightthickness=0, padx=8, pady=8, height=6, cursor="arrow", font=font)
        details.tag_configure("label", font=window.bold_font)
        details.tag_configure("note", foreground=_CHANGED_TEXT)
        details.configure(state="disabled")
        details.grid(row=5, column=0, sticky="nsew", pady=(8, 0))
        bar = ttk.Scrollbar(frame, orient="vertical", command=details.yview)
        bar.grid(row=5, column=1, sticky="ns", pady=(8, 0))
        details.configure(yscrollcommand=bar.set)
        tree.bind("<<TreeviewSelect>>", lambda _event: self._show_details())
        tree.bind("<Return>", lambda _event: self.take() or "break")
        tree.bind("<Double-Button-1>", lambda event: self.take() or "break" if tree.identify_row(event.y) else None)
        tree.bindtags((str(tree), "Treeview", "all"))  # x and k are no keys of the list here
        details.bindtags((str(details), "Text", "all"))
        field.bindtags((str(field), field.winfo_class(), "all"))
        field.bind("<Return>", lambda _event: self.search() or "break")
        for widget in (field, tree, details):
            widget.bind("<Escape>", lambda _event: self.answer.set(0) or "break")
            window.bind_zoom(widget)
        self._show_details()

    def _hit(self):
        chosen = self.tree.selection()
        return self.hits[int(chosen[0])] if chosen else None

    def _show(self, text: str, good: bool = True) -> None:
        self.result.configure(text=text, foreground=_WHITE if good else _CHANGED_TEXT)

    def _ask(self, text: str, work):
        """work() while the window only shows text; None if Esc stopped it or it failed (then that is shown)."""
        from workbench_scrape_run import error_text
        from workbench_screenscraper import LOGIN, ScreenScraperError, Stopped

        shield = self.window._shield
        self.stop.clear()
        self._show(text)
        self.window.root.update_idletasks()
        shield.bind("<Escape>", lambda _event: self.stop.set())
        try:
            return self.window._wait_for(work)
        except Stopped:
            self._show(tr("scrape.search.stopped"), False)
        except ScreenScraperError as error:
            self._show(error_text(error.kind), False)
            if error.kind == LOGIN:  # the account is asked for again (Merkliste 246)
                self.refused = error_text(error.kind)
                self.answer.set(0)
        except (OSError, ValueError) as error:
            self._show(str(error), False)
        finally:
            shield.unbind("<Escape>")
            self.stop.clear()
        return None

    def search(self) -> None:
        from workbench_scrape_run import search_games

        text = self.text.get().strip()
        if not text:
            return
        hits = self._ask(tr("scrape.search.running"), lambda: search_games(self.client, self.one, text))
        if hits is None:
            return
        self.hits = hits
        self.tree.delete(*self.tree.get_children())
        for number, hit in enumerate(hits):
            self.tree.insert("", "end", str(number), text=hit.name, values=(hit.year, hit.publisher, hit.players))
        if hits:
            self._show(tr("scrape.search.found", count=len(hits)))
            self.tree.selection_set("0")
            self.tree.focus("0")
            self.tree.focus_set()
        else:
            self._show(tr("scrape.search.none"), False)
            self.first.focus_set()
        self._show_details()

    def _show_details(self) -> None:
        from workbench_scrape_run import shown_name

        hit, text = self._hit(), self.details
        gift = hit is not None and [*hit.gift.values, *hit.gift.media]
        self.take_button.state(["!disabled"] if gift else ["disabled"])
        text.configure(state="normal")
        text.delete("1.0", "end")
        if hit is not None:
            if gift:
                text.insert("end", tr("scrape.search.fills") + " ", "label")
                text.insert("end", ", ".join(map(shown_name, gift)) + "\n")
                if hit.replaces:
                    text.insert("end", tr("scrape.search.replaces") + "\n", "note")
            else:
                text.insert("end", tr("scrape.search.nothing") + "\n", "note")
            if description := hit.about:
                text.insert("end", "\n" + description)
        text.configure(state="disabled")

    def take(self) -> None:
        from workbench_scrape_run import take_hit

        hit = self._hit()
        if hit is None or not (hit.gift.values or hit.gift.media):
            return
        gift = self._ask(tr("scrape.search.loading"), lambda: take_hit(self.client, self.one, hit))
        if gift is None:
            return
        if not gift.values and not gift.media:
            self._show(tr("scrape.search.nothing"), False)
            return
        self.gift = gift
        self.answer.set(1)


class KeysPanel:
    """All keys of the current view, grouped, in place of the list or the overview (F1 or ?)."""

    def __init__(self, window: "ReviewWindow", context: str):
        from workbench_keys import key_notes, key_sections, keys_title

        self.window = window
        self.context = context
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        heading = ttk.Frame(frame)
        heading.pack(fill="x", pady=(0, 12))
        ttk.Label(heading, text=keys_title(context), font=window.bold_font, foreground=_KEEP_TEXT).pack(side="left")
        ttk.Label(heading, text=tr("keys.close_hint"), foreground=_LIGHT_GRAY).pack(side="right")
        columns = ttk.Frame(frame)
        columns.pack(fill="x", anchor="nw")
        sections = key_sections(context, window=True, collection=window.collection_root is not None)
        left = (len(sections) + 1) // 2  # the first half of the sections on the left, the rest on the right
        self.key_labels = []
        self._texts = []  # per column: (its frame, what the keys do)
        columns.bind("<Configure>", self._fit_texts)
        for part in (sections[:left], sections[left:]):
            column = ttk.Frame(columns)
            column.pack(side="left", fill="y", anchor="nw", padx=(0, 48 if not self._texts else 0))
            texts = []
            self._texts.append((column, texts))
            row = 0
            for title, rows in part:
                ttk.Label(column, text=title.upper(), font=window.bold_font).grid(
                    row=row, column=0, columnspan=2, sticky="w", pady=(0 if row == 0 else 12, 4))
                for key, text in rows:
                    row += 1
                    ttk.Label(column, text=key, font=window.bold_font, foreground=_KEEP_TEXT).grid(
                        row=row, column=0, sticky="w", padx=(16, 24))
                    label = ttk.Label(column, text=text)
                    label.grid(row=row, column=1, sticky="w")
                    texts.append(label)
                    self.key_labels.append((key, text))
                row += 1
        self.notes = key_notes(context)
        if self.notes:
            ttk.Label(frame, text=tr("keys.section.notes").upper(), font=window.bold_font).pack(
                anchor="w", pady=(16, 4))
            for note in self.notes:  # one point each, wrapped under its own text
                line = ttk.Frame(frame, padding=(16, 0, 0, 2))
                line.pack(fill="x", anchor="w")
                ttk.Label(line, text="•", foreground=_KEEP_TEXT).pack(side="left", anchor="n", padx=(0, 10))
                label = ttk.Label(line, text=note)
                label.pack(side="left", fill="x", expand=True, anchor="w")
                label.bind("<Configure>", lambda event, label=label: label.configure(
                    wraplength=max(event.width, 1)))

    def _fit_texts(self, event) -> None:
        """A window too narrow for both columns wraps the texts instead of cutting them off."""
        font = tkfont.nametofont("TkDefaultFont")
        wide = [max(font.measure(label.cget("text")) for label in texts) + 4 for _column, texts in self._texts]
        keys = [int(column.grid_bbox(0, 0, 0, max(column.grid_size()[1] - 1, 0))[2]) for column, _texts in self._texts]
        room = event.width - 48 - sum(keys)
        if sum(wide) > room > 0:
            narrow = min(range(len(wide)), key=wide.__getitem__)
            wide[narrow] = min(wide[narrow], room // 2)
            wide[1 - narrow] = room - wide[narrow]
        for (_column, texts), width in zip(self._texts, wide):
            for label in texts:
                if str(label.cget("wraplength")) != str(width):
                    label.configure(wraplength=width)


class GoldenPanel:
    """g in the overview: the golden copy, one row per folder, in yellow. Enter shows a folder's files, o opens it,
    b and p lead to the devices; g or Esc go back to the overview."""

    devices = False
    _COLUMNS = ("sources", "games", "size", "media", "complete", "gamelist", "state")
    _NUMERIC = ("games", "size", "media", "complete")

    def __init__(self, window: "ReviewWindow", rows, golden: Path):
        self.window = window
        self.rows = {row.name: row for row in rows}
        self.golden = golden
        self.found = workbench_search.Found()  # the games the search shows below their folders (P4)
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(heading, text=workbench_way.title(workbench_way.GOLDEN), font=window.bold_font).pack(side="left")
        self.count = ttk.Label(heading, text=workbench_way.counted("way.platforms", len(self.rows)),
                               foreground=_LINE_COLOR)
        self.count.pack(side="left", padx=(16, 0))
        row = self.button_row = _FlowRow(heading)  # what does not fit moves to a further line
        row.pack(side="left", fill="x", expand=True)
        self.open_button = ttk.Button(row, text=tr("overview.open"), command=self.open)
        # What is missing comes from ScreenScraper (Merkliste 163); while it runs the button stops it.
        self.scrape_button = ttk.Button(row, text=tr("scrape.button"), command=window.scrape)
        self.more_button = _MoreButton(row, self.more_entries)
        self.next_button = ttk.Button(row)
        # greyed out while the program works (Merkliste 38)
        self.controls = [self.open_button, self.scrape_button, self.more_button, self.next_button]
        for widget in self.controls:
            row.add(widget)
        tree = self.tree = ttk.Treeview(frame, columns=self._COLUMNS, selectmode="browse")
        tree.heading("#0", text=tr("golden.overview.folder"), anchor="w")
        for column in self._COLUMNS:
            numeric = column in self._NUMERIC
            anchor = "e" if numeric else "center" if column == "gamelist" else "w"
            tree.heading(column, text=self._title(column), anchor=anchor)
            tree.column(column, anchor=anchor, stretch=column == "sources")
        self.fit_columns()
        tree.tag_configure("total", font=window.bold_font)
        tree.tag_configure("maker", font=window.bold_font, foreground=_CHANGED_TEXT)  # yellow, the golden copy's color
        tree.tag_configure("outdated", foreground=_OUTDATED_TEXT)  # blue: not the headings' yellow (Merkliste 205)
        tree.tag_configure("more", foreground=_LINE_COLOR)
        tree.tag_configure("separator", foreground=_LINE_COLOR)
        tree.grid(row=2, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=2, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        tree.bind("<Return>", lambda _event: self.open() or "break")
        tree.bind("<Double-Button-1>", lambda _event: self.open() or "break")
        tree.bind("<Configure>", self._fit_sources, add="+")
        self.show()
        if self.order:  # the first folder, below its manufacturer's heading
            tree.selection_set(self.order[0])
            tree.focus(self.order[0])

    def set_rows(self, rows) -> None:
        """New numbers (after F12): the page stays, with the same folder chosen."""
        self.rows = {row.name: row for row in rows}
        self.count.configure(text=workbench_way.counted("way.platforms", len(self.rows)))
        self.fit_columns()
        self.show()

    def show_next_step(self) -> None:
        """The colored button: bring outdated platforms up to date, else export."""
        number = sum(row.state in ("outdated", "scraped") for row in self.rows.values())
        if number:
            self.next_button.configure(text=_with_key(workbench_way.counted("way.update", number), "F12"),
                                       style=_PRIMARY[workbench_way.GOLDEN], command=self.window.confirm_delete)
        elif self.rows and workbench_way.waiting(self.window._way_facts):  # Merkliste 307
            self.next_button.configure(text=_with_key(tr("keys.short.cleanup_all"), "F12"),
                                       style=_PRIMARY[workbench_way.GOLDEN], command=self.window.confirm_delete)
        else:
            self.next_button.configure(text=_with_key(tr("profile.export").rstrip("."), "b"),
                                       style=_PRIMARY[workbench_way.DEVICES], command=self.window.export_profile)

    def more_entries(self) -> list:
        window = self.window
        return [(tr("way.open_folder"), "o", window._open_golden_folder, True),
                (tr("keys.short.cleanup_all"), "F12", window.confirm_delete, True),
                (tr("profile.export"), "b", window.export_profile, True),
                None, (tr("keys.short.all"), "F1", window.toggle_keys, True)]

    def set_busy(self, busy: bool) -> None:
        """While something runs the buttons are greyed out, and back again afterwards (Merkliste 38)."""
        for widget in self.controls:
            if widget.winfo_exists():
                widget.state(["disabled"] if busy else ["!disabled"])
        self.show_scraping(busy and self.window.scrape_stop is not None)

    def show_scraping(self, running: bool) -> None:
        """During a run with ScreenScraper its button stops it."""
        self.scrape_button.configure(text=tr("scrape.stop" if running else "scrape.button"))
        if running:
            self.scrape_button.state(["disabled"] if self.window.scrape_stop.is_set() else ["!disabled"])

    @staticmethod
    def _title(column: str) -> str:
        return tr(f"golden.overview.{column}")

    def fit_columns(self) -> None:
        """Every column as wide as its heading and its longest value, in the window's font: when the page opens
        and when the font size changes."""
        from workbench_golden import megabytes
        from workbench_platforms import group_rows

        font, bold = tkfont.nametofont("TkDefaultFont"), self.window.bold_font
        rows = list(self.rows.values())
        # A folder sits two steps in, below its manufacturer (as in the overview): megadrive was cut off with a
        # fixed number of pixels (Merkliste 124).
        widest = max([font.measure(tr("golden.overview.folder")), bold.measure(tr("overview.total"))]
                     + [font.measure(" " * 6 + row.name) for row in rows]
                     + [bold.measure(label) for label, _members in group_rows(rows)])
        self._folder_width = widest + 40
        self._fit_folders()
        sample = {"games": "99,999", "size": "9,999 MB", "media": "99,999", "complete": "100 %",
                  "state": tr("overview.golden.outdated")}
        for column in self._COLUMNS:
            width = max(font.measure(self._title(column)), font.measure(sample.get(column, "")))
            if column == "size":  # the sum is the longest, in bold
                width = max(width, bold.measure(megabytes(sum(row.size for row in rows))))
            width += 32
            self.tree.column(column, width=max(width, 200) if column == "sources" else width)
        self._fit_sources()

    def _fit_folders(self) -> None:
        """The first column holds the names of the games found too, up to half the table; "From" gives way."""
        font = tkfont.nametofont("TkDefaultFont")
        titles = sorted((game.title for games in self.found.games.values() for game in games), key=len)[-20:]
        width = max((font.measure(" " * 10 + title) + 40 for title in titles), default=0)
        width = max(self._folder_width, min(width, max(self.tree.winfo_width() // 2, 200)))
        if self.tree.column("#0", "width") != width or self.tree.column("#0", "stretch"):
            self.tree.column("#0", width=width, stretch=False)

    def _fit_sources(self, _event=None) -> None:
        """"From" takes what the other columns leave: Tk does not shrink it by itself, so that gamelist and state
        were cut off on the right."""
        tree = self.tree
        available = tree.winfo_width()
        if available <= 1:  # not drawn yet: <Configure> fits it
            return
        shown = [column for column in self._COLUMNS if column != "sources"]
        others = tree.column("#0", "width") + sum(tree.column(column, "width") for column in shown)
        width = max(available - others - 4, 120)
        if tree.column("sources", "width") != width:
            tree.column("sources", width=width)

    _MAKER = "*maker*"  # + the manufacturer's label: the heading row of a group

    def show(self) -> None:
        """The rows by manufacturer as in the overview (a heading with the group's sums, its folders below it by
        the year the console came out)."""
        from workbench_golden import complete_of, megabytes
        from workbench_platforms import group_rows

        pattern, filters = self.window.golden_search.get(), self.window.filters["golden"]
        self.found, names = workbench_search.shown_golden(self.rows, pattern, filters)
        shown_rows = [row for row in self.rows.values() if row.name in names]
        tree = self.tree
        chosen = tree.selection()
        tree.delete(*tree.get_children())
        self._fit_folders()
        self._fit_sources()
        self.show_next_step()  # the states may have changed
        self.order = []  # the folders as shown
        for label, members in group_rows(shown_rows, by_year=True):
            group = self._MAKER + label
            tree.insert("", "end", group, text=label, tags=("maker",), open=True,
                        values=("", _count(sum(row.games for row in members)), megabytes(sum(row.size for row in members)),
                                _count(sum(row.media for row in members)), _percent(complete_of(members)), "", ""))
            for row in members:
                tags = ("outdated",) if row.state in ("outdated", "scraped") else ()
                tree.insert(group, "end", row.name, text=row.name, tags=tags,
                            values=(", ".join(_shown_key(key) for key in row.sources), _count(row.games),
                                    megabytes(row.size), _count(row.media), _percent(row.complete),
                                    tr("golden.overview.yes") if row.gamelist else "–",
                                    tr(f"overview.golden.{row.state}") if row.state else ""))
                tree.item(row.name, open=True)
                for game in self.found.games.get(row.name, ()):  # what the search found in it (P4)
                    tree.insert(row.name, "end", game.row, text=game.title, tags=("found",),
                                values=["" if column != "size" else megabytes(game.size) for column in self._COLUMNS])
                if row.name in self.found.more:
                    tree.insert(row.name, "end", workbench_search.more_row(row.name), tags=("more",),
                                text=tr("search.more", number=_count(self.found.more[row.name])))
                self.order.append(row.name)
        rows = shown_rows
        total_size = sum(row.size for row in rows)  # with a filter the sums of what is shown
        # A line above the total, as in the overview (Merkliste 252).
        tree.insert("", "end", "*line*", text=_LINE_TEXT, values=(_LINE_TEXT,) * len(self._COLUMNS), tags=("separator",))
        if self.found.total:  # while searching: what was found (Merkliste 273)
            tree.insert("", "end", "*total*", text=tr("overview.found"), tags=("total",),
                        values=("", _count(self.found.total), megabytes(self.found.size), "", "", "", ""))
        else:
            tree.insert("", "end", "*total*", text=tr("overview.total"), tags=("total",),
                        values=("", _count(sum(row.games for row in rows)),
                                megabytes(total_size), _count(sum(row.media for row in rows)),
                                _percent(complete_of(rows)), "", ""))
        for item in chosen:
            if tree.exists(item):
                tree.selection_set(item)
                tree.focus(item)
        if not tree.selection() and self.order:  # what was chosen is filtered away
            tree.selection_set(self.order[0])
            tree.focus(self.order[0])
        if pattern.strip() or filters:
            self.window.status.set(workbench_search.status(self.found, len(shown_rows)))

    def searched(self) -> None:
        """Something else is typed: as in the overview."""
        from workbench_golden import folder_matches

        game = self.selected_game()
        self.show()
        pattern = self.window.golden_search.get()
        if not pattern.strip() and not self.window.filters["golden"]:
            self.window.status.set("")
            if game is not None and self.tree.exists(game.platform):
                self._highlight(game.platform)
            return
        row = self.selected()
        if not self.found.games or (row is not None and pattern.strip() and folder_matches(row, pattern)):
            return
        self._highlight(workbench_search.first_row(
            self.found, self.order, lambda name: pattern.strip() and folder_matches(self.rows[name], pattern)))

    def _highlight(self, row: str | None) -> None:
        if row is not None and self.tree.exists(row):
            self.tree.selection_set(row)
            self.tree.focus(row)
            self.tree.see(row)

    def selected(self):
        selection = self.tree.selection()
        return self.rows.get(selection[0]) if selection else None

    def selected_game(self):
        """The found game the cursor stands on; None on every other row."""
        selection = self.tree.selection()
        return self.found.rows().get(selection[0]) if selection else None

    def take(self, _take: bool) -> None:
        """x and k are for single games."""
        self.window.status.set(tr("profile.hand_choose"))

    def open(self) -> None:
        if self.window._golden_busy():
            return
        row, game = self.selected(), self.selected_game()
        selection = self.tree.selection()
        if game is not None:
            row = self.rows[game.platform]
        elif selection and workbench_search.is_more_row(selection[0]):
            row = self.rows[workbench_search.more_platform(selection[0])]
        if row is not None:
            self.window.open_golden_view(row.platform, row.state, game)


def _sign_png(kind: str, size: int) -> bytes:
    """The sign in front of a device: a dot for the network and a drive, a square for a card, a ring for offline
    (Merkliste 294). Smooth edges, with room to the right."""
    color, shape = _SIGN_LOOKS[kind]
    red, green, blue = (int(color[at:at + 2], 16) for at in (1, 3, 5))
    width, middle, fine = 2 * size, size / 2, 4

    def inside(x: float, y: float) -> bool:
        away = (x - middle) ** 2 + (y - middle) ** 2
        if shape == "square":
            return max(abs(x - middle), abs(y - middle)) <= middle * 0.85
        return away <= middle ** 2 and (shape == "dot" or away >= (middle * 0.68) ** 2)

    return _png([[(red, green, blue, 255 * sum(
        inside(x + (a + 0.5) / fine, y + (b + 0.5) / fine) for a in range(fine) for b in range(fine)) // fine ** 2)
        for x in range(width)] for y in range(size)])


def _png(rows: list) -> bytes:
    """A PNG file of rows of (red, green, blue, alpha)."""
    import struct
    import zlib

    def chunk(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    lines = b"".join(b"\0" + b"".join(map(bytes, row)) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(lines)) + chunk(b"IEND", b""))


def _check_png(size: int, shown: bool = True) -> bytes:
    """The mark of a verified file: a cream check in an orange circle with a brown edge, with room to the right.
    Drawn for each size, so that it stays sharp. shown=False: only its room, so that the names below each other
    begin at the same place."""
    width, fine = size + max(size // 3, 4), 4
    if not shown:
        return _png([[(0, 0, 0, 0)] * width] * size)
    brown, orange, cream = (90, 37, 18), (229, 100, 36), (253, 240, 222)
    points = (0.286, 0.522), (0.426, 0.660), (0.712, 0.369)  # the check, in parts of the circle's width

    def away(x: float, y: float) -> float:
        """How far from the line of the check."""
        found = 1.0
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            part = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2)
            part = min(max(part, 0), 1)
            found = min(found, math.hypot(x - x1 - part * (x2 - x1), y - y1 - part * (y2 - y1)))
        return found

    def color(x: float, y: float):
        middle = math.hypot(x - 0.5, y - 0.5)
        if middle > 0.5:
            return None
        line = away(x, y)
        return cream if line <= 0.062 else brown if line <= 0.108 or middle > 0.444 else orange

    def pixel(column: int, row: int) -> tuple:
        found = [part for a in range(fine) for b in range(fine) if (part := color(
            (column + (a + 0.5) / fine) / size, (row + (b + 0.5) / fine) / size)) is not None]
        if not found:
            return 0, 0, 0, 0
        return (*(sum(part[index] for part in found) // len(found) for index in range(3)),
                255 * len(found) // fine ** 2)

    return _png([[pixel(column, row) for column in range(width)] for row in range(size)])


def _box(parent, padx: int = 0, pady: int = 0) -> tk.Frame:
    """A thin frame around what belongs together on the page Devices (Merkliste 296)."""
    return tk.Frame(parent, background=_BLACK, highlightthickness=1, highlightbackground=_GRAY, highlightcolor=_GRAY,
                    padx=padx, pady=pady)


class DevicesPanel:
    """The station Devices (P6, step 5), in blue: a row per device with whether it is online, its games and its state;
    below it what goes along, what the next export changes and how full the card is. Enter shows the games of a
    device, + makes one, e edits it, Del deletes it, b exports it; g leads to the golden copy, Esc back. The states come from
    workbench_devices.Watch, which works in the background."""

    devices = True
    _COLUMNS = ("online", "system", "target", "games", "size", "state")
    _NUMERIC = ("games", "size")

    def __init__(self, window: "ReviewWindow", rows, golden: Path, profiles):
        self.window = window
        self.rows = {row.name: row for row in rows}  # the golden copy's folders, for the form and the games
        self.golden = golden
        self.profiles = list(profiles)
        self.watch = window.device_watch()
        self.found: dict = {}  # name -> the games of the device the search found
        self._kinds: dict[str, str] = {}  # row -> how its device is reached
        self._signs: dict = {}  # (kind, size) -> its picture
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)  # the table is as high as its devices need: _fit_table (Merkliste 287)
        heading = self.heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(heading, text=workbench_way.title(workbench_way.DEVICES), font=window.bold_font).pack(side="left")
        self.count = ttk.Label(heading, foreground=_LINE_COLOR)
        self.count.pack(side="left", padx=(16, 0))
        row = self.button_row = _FlowRow(heading)
        row.pack(side="left", fill="x", expand=True)
        self.new_button = ttk.Button(row, text=_with_key(tr("profile.new"), "+"), command=window.new_profile)
        self.edit_button = ttk.Button(row, text=_with_key(tr("profile.edit").rstrip("."), "e"),
                                      command=window.edit_profile)
        self.more_button = _MoreButton(row, self.more_entries)
        self.next_button = ttk.Button(row, style=_PRIMARY[workbench_way.DEVICES], command=window.export_profile)
        self.controls = [self.new_button, self.edit_button, self.more_button, self.next_button]
        for widget in self.controls:
            row.add(widget)
        table = _box(frame)
        table.grid(row=1, column=0, columnspan=2, sticky="nsew")
        table.columnconfigure(0, weight=1)
        tree = self.tree = ttk.Treeview(table, columns=self._COLUMNS, selectmode="browse", height=4)
        tree.heading("#0", text=tr("devices.column.device"), anchor="w")
        for column in self._COLUMNS:
            anchor = "e" if column in self._NUMERIC else "w"
            tree.heading(column, text=tr(f"devices.column.{column}") + (_CELL_GAP if anchor == "e" else ""), anchor=anchor)
            tree.column(column, anchor=anchor, stretch=column == "target")
        tree.tag_configure("changes", font=window.bold_font)
        tree.tag_configure("offline", foreground=_LINE_COLOR)
        tree.tag_configure("found", foreground=_WHITE)
        tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        self.empty = ttk.Label(frame, text=tr("devices.empty"), foreground="#bbbbbb", justify="left")
        around = self.details = ttk.Frame(frame, padding=(0, 8, 0, 0))
        around.grid(row=2, column=0, columnspan=2, sticky="new")
        around.columnconfigure(0, weight=1)
        info = self.info_box = _box(around, 10, 6)  # what goes along and what changes
        info.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        info.columnconfigure((0, 1), weight=1, uniform="half")
        details = _box(around, 10, 6)  # how far the export is, and how full the drive
        details.grid(row=1, column=0, sticky="ew")
        details.columnconfigure((0, 1), weight=1, uniform="half")
        self.parts = [ttk.Frame(info), ttk.Frame(info)]
        for column, part in enumerate(self.parts):
            part.grid(row=0, column=column, sticky="nw", padx=(0, 24))
        self.now = None  # the export that runs or has just ended (workbench_export.ExportNow, Merkliste 287)
        self.now_part = ttk.Frame(details)  # below the two parts, or alone (_both_fit)
        self.now_part.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.now_part.columnconfigure(1, weight=1)
        self.now_part.grid_remove()
        self._now_drawn = None
        place = self.place_line = ttk.Frame(details)
        place.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        self.place = ttk.Label(place, font=window.bold_font)
        self.place.pack(side="left")
        self.light = ttk.Label(place)  # the indicator, green or grey (Merkliste 260)
        self.light.pack(side="left", padx=(16, 0))
        self.total = ttk.Label(place, foreground="#bbbbbb")
        self.total.pack(side="left", padx=(16, 0))
        self.bar = tk.Canvas(details, height=18, background=_BLACK, highlightthickness=1, highlightbackground=_GRAY,
                             borderwidth=0)
        self.bar.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.bar.bind("<Configure>", lambda _event: self._draw_bar())
        self.legend = ttk.Frame(details)
        self.legend.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        # the same after the next export, only while there is one to do (Merkliste 285)
        self.after_title = ttk.Label(details, text=tr("devices.after"), font=window.bold_font)
        self.after_title.grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 4))
        self.after_bar = tk.Canvas(details, height=18, background=_BLACK, highlightthickness=1,
                                   highlightbackground=_GRAY, borderwidth=0)
        self.after_bar.grid(row=6, column=0, columnspan=2, sticky="ew")
        self.after_bar.bind("<Configure>", lambda _event: self._draw_bar())
        self.after_legend = ttk.Frame(details)
        self.after_legend.grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._drawn = None
        tree.bind("<Return>", lambda _event: self.open() or "break")
        tree.bind("<Double-Button-1>", self._double_click)
        tree.bind("<<TreeviewSelect>>", lambda _event: self._chosen())
        tree.bind("<Configure>", lambda _event: self._fit_target(), add="+")
        frame.bind("<Configure>", lambda event: self.empty.configure(wraplength=max(event.width - 96, 200))
                   if event.widget is frame else None)
        for widget in (frame, around, heading):
            widget.bind("<Configure>", lambda _event: self._fit_table(), add="+")
        frame.bind("<Destroy>", lambda event: self._closed() if event.widget is frame else None)
        self.show()
        self.check()
        self._seen = -1
        self._poll()

    # What is known ---------------------------------------------------------------------------------

    def check(self, only: str | None = None) -> None:
        """Looks at all devices anew in the background, or at one; only "": those not known yet."""
        window = self.window
        try:
            config = window.config_loader()
        except (OSError, ValueError) as error:
            window.status.set(str(error))
            return
        rows = window.overview_panel.rows.values() if window.overview_panel is not None else None
        gc.disable()  # as for all work in the background: _enable_gc_when_idle
        self.watch.start(self.profiles, config, rows, only)
        window._enable_gc_when_idle()

    def _closed(self) -> None:
        self.watch.stop(2)

    def _poll(self) -> None:
        if not self.frame.winfo_exists():
            return
        if self.watch.version != self._seen:
            self._seen = self.watch.version
            self.show()
            self.window._refresh_way()
        elif self.now is not None and not self.now.finished:
            self._chosen()
        self.frame.after(200, self._poll)

    @property
    def profile(self):
        """The profile of the device the cursor stands on."""
        chosen = self.tree.selection()
        name = (self.tree.parent(chosen[0]) or chosen[0]) if chosen else None
        return next((profile for profile in self.profiles if self._key(profile) == name), None)

    @property
    def device(self):
        profile = self.profile
        return self.watch.devices.get(profile.name) if profile is not None else None

    @staticmethod
    def _key(profile) -> str:
        return "device:" + profile.name

    def set_profiles(self, profiles, name: str | None = None) -> None:
        """After a device was made, changed or deleted; name: the one the cursor goes to."""
        self.profiles, self.now = list(profiles), None
        self.show()
        if name is not None:
            self._highlight(name)

    def set_rows(self, rows) -> None:
        self.rows, self.now = {row.name: row for row in rows}, None

    def follow(self, now) -> None:
        """An export begins: it is shown below the table until something else is done here; None: no more."""
        self.now = now
        self.show()

    def check_again(self) -> None:
        self.now = None
        self.check()

    def _fit_table(self) -> None:
        """The table is as high as its rows need, six at least where there is room (Merkliste 293), and gives way
        where they are too many (287)."""
        tree, frame = self.tree, self.frame
        if frame.winfo_height() <= 1:
            return
        around, line = self._table_size()
        rows = sum(1 + len(tree.get_children(item)) for item in tree.get_children())
        room = frame.winfo_height() - 16 - self.heading.winfo_reqheight() - 8 - around - 2  # 2: its frame
        if self.details.winfo_manager():
            room -= self.details.winfo_reqheight()
        height = max(min(max(rows, 6), room // line), 2)
        if height != int(tree.cget("height")):
            tree.configure(height=height)

    # The table -------------------------------------------------------------------------------------

    def fit_columns(self) -> None:
        font, bold = tkfont.nametofont("TkDefaultFont"), self.window.bold_font
        size = max(8, round(font.metrics("linespace") * 0.55))
        for key, kind in self._kinds.items():
            if kind and (kind, size) not in self._signs:
                self._signs[kind, size] = tk.PhotoImage(master=self.window.root, data=_sign_png(kind, size))
            self.tree.item(key, image=self._signs[kind, size] if kind else "")
        for column, texts in self._texts.items():
            title = tr("devices.column.device") if column == "#0" else tr(f"devices.column.{column}") + _CELL_GAP
            width = max([font.measure(title), *(bold.measure(text) for text in texts)]) + (48 + 2 * size if column == "#0" else 24)
            self.tree.column(column, width=min(width, max(420, font.measure("M" * 36))), stretch=column == "target")
        self._fit_target()
        self._fit_table()

    def _fit_target(self) -> None:
        """The target takes what the other columns leave; where that is next to nothing, it stands below only. Too
        narrow even so: the names give way, so that the state stays visible."""
        others = [column for column in self._COLUMNS if column != "target"]
        room = self.tree.winfo_width() - sum(self.tree.column(column, "width") for column in ("#0", *others)) - 4
        shown = self._COLUMNS if room >= 120 or self.tree.winfo_width() <= 1 else tuple(others)
        if tuple(self.tree["displaycolumns"]) != shown:
            self.tree.configure(displaycolumns=shown)
        if room >= 120:
            self.tree.column("target", width=room)
        elif room < 0 < self.tree.winfo_width() - 1:
            self.tree.column("#0", width=max(120, self.tree.column("#0", "width") + room))

    def show(self) -> None:
        from workbench_devices import Device, connection, connection_text, find, gigabytes, reached_text, state_text
        from workbench_export import backend_label

        tree, chosen = self.tree, self.tree.selection()
        at = tree.index(chosen[0]) if chosen and not tree.parent(chosen[0]) else 0
        devices = [(profile, self.watch.devices.get(profile.name) or Device(profile.name)) for profile in self.profiles]
        shown, self.found, total = find(devices, self.window.devices_search.get())
        tree.delete(*tree.get_children())
        self._texts, self._kinds = {column: [] for column in ("#0", *self._COLUMNS)}, {}
        for profile, device in shown:
            values = (connection_text(device), backend_label(profile.backend), device.target,
                      _count(device.games) if device.games is not None else "…",
                      gigabytes(device.size) if device.games is not None else "…", state_text(device, self.now))
            tags = ("offline",) if device.online is False or device.other else ("changes",) if device.known and device.changes else ()
            key = self._key(profile)
            self._kinds[key] = connection(device)
            tree.insert("", "end", key, text=profile.name, tags=tags, open=True,
                        values=[value + _CELL_GAP if column in self._NUMERIC else value
                                for column, value in zip(self._COLUMNS, values)])
            for column, text in zip(self._texts, (profile.name, *values)):
                self._texts[column].append(text)
            for folder, rom in self.found.get(profile.name, ()):
                tree.insert(key, "end", f"{key}/{folder}/{rom}", text=f"{folder} · {PurePosixPath(rom).stem}", tags=("found",))
        self.fit_columns()
        reached = reached_text(device for _profile, device in devices)
        self.count.configure(text=_count(len(self.profiles)) + (f" · {reached}" if reached else ""))
        if self.profiles:
            self.empty.grid_remove()
        else:
            self.empty.grid(row=1, column=0, sticky="nw", padx=16, pady=48)
            self.empty.lift()
        keep = next((item for item in chosen if tree.exists(item)), None)
        if keep is None and tree.get_children():
            keep = tree.get_children()[min(at, len(tree.get_children()) - 1)]
        if keep is not None:
            tree.selection_set(keep)
            tree.focus(keep)
            tree.see(keep)
        self._chosen()
        if self.window.devices_search.get().strip():
            self.window.status.set(tr("devices.found", devices=workbench_way.counted("way.profiles", len(shown)),
                                      games=workbench_way.counted("way.games", total)))

    def searched(self) -> None:
        self.show()
        if not self.window.devices_search.get().strip():
            self._chosen()

    def _highlight(self, name: str) -> None:
        key = "device:" + name
        if self.tree.exists(key):
            self.tree.selection_set(key)
            self.tree.focus(key)
            self.tree.see(key)
            self._chosen()

    def step(self) -> None:
        """p: the next device."""
        names = [profile.name for profile in self.profiles]
        if names:
            profile = self.profile
            self._highlight(names[(names.index(profile.name) + 1) % len(names) if profile is not None else 0])

    # The chosen device -----------------------------------------------------------------------------

    def _chosen(self) -> None:
        from workbench_devices import next_export, next_title, online_text, place_text, rules, status_text

        profile, device = self.profile, self.device
        self.refresh_buttons()
        if profile is None or device is None:
            self.details.grid_remove()
            return
        self.details.grid()
        if self.now is not None and self.now.finished and self.now.name != profile.name:
            self.now = None  # the result was read
        self._show_now(self._now_here())
        window = self.window
        if not window.devices_search.get().strip() and window._busy is None and window.golden_panel is self \
                and window.info_panel is None and window.profile_form is None:
            window.status.set(" · ".join(text for text in (status_text(device), place_text(device)) if text)
                              if device.online is not False and not device.other else f"{device.name}: {place_text(device)}")
        lines = ((tr("devices.what"), rules(profile, device)),
                 (next_title(device, self._now_here()), next_export(device)))
        if self._drawn != lines:
            self._drawn = lines
            for part, (title, rows) in zip(self.parts, lines):
                for child in part.winfo_children():
                    child.destroy()
                ttk.Label(part, text=title, font=window.bold_font, foreground=_STATION_COLORS[workbench_way.DEVICES]).grid(
                    row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
                for number, (name, value) in enumerate(rows, 1):
                    if not name:  # a warning
                        ttk.Label(part, text=value, wraplength=600, justify="left", font=window.bold_font,
                                  foreground=_RED).grid(row=number, column=0, columnspan=2, sticky="w")
                        continue
                    ttk.Label(part, text=name, foreground="#999999").grid(row=number, column=0, sticky="nw", padx=(0, 24))
                    ttk.Label(part, text=value, wraplength=420, justify="left").grid(row=number, column=1, sticky="w")
        self.place.configure(text=device.place.text() if device.place is not None else "")
        self.light.configure(text=online_text(device), foreground=_KEEP_TEXT if device.here else _LINE_COLOR)
        self._draw_bar()

    def _now_here(self):
        """The export of the device the cursor stands on, or None."""
        return self.now if self.now is not None and self.profile is not None and self.now.name == self.profile.name else None

    def _show_now(self, now) -> None:
        """How far the export is, below what goes along and what it changes (Merkliste 287, 291)."""
        from workbench_devices import export_lines, export_rows, export_title

        if now is None:
            if self.now_part.winfo_manager():
                self.now_part.grid_remove()
                self.place_line.grid(pady=(0, 4))
                self.info_box.grid()
            return
        if not self.now_part.winfo_manager():
            self.now_part.grid()
            self.place_line.grid(pady=(10, 4))
        both = self._both_fit()
        if both != bool(self.info_box.winfo_manager()):
            self.info_box.grid() if both else self.info_box.grid_remove()
        title, rows, lines = export_title(now), export_rows(now), export_lines(now)
        shape = now.finished, now.step == "part", [(name, share is None) for name, share, _files, _size in rows], len(lines)
        if self._now_drawn is None or self._now_drawn[0] != shape or not self._now_drawn[1].winfo_exists():
            self._build_now(shape, now, rows, lines)
        _shape, heading, bars, values = self._now_drawn
        heading.configure(text=title)
        for (_name, share, files, size), (canvas, label, amount) in zip(rows, bars):
            label.configure(text=files if canvas is not None else f"{files} · {size}")
            amount.configure(text=size if canvas is not None else "")
            if canvas is not None:
                canvas.share = share
                self._draw_share(canvas)
        for (name, value), (label, text) in zip(lines, values):
            label.configure(text=name)
            text.configure(text=value)

    def _both_fit(self) -> bool:
        """Whether the two parts have room above the export, with both bars and the smallest table; a low window
        shows only the export. Asks for no height that depends on the answer, or it would go back and forth."""
        if self.frame.winfo_height() <= 1:
            return False
        around, line = self._table_size()
        below = (self.now_part, self.place_line, self.bar, self.legend, self.after_title, self.after_bar, self.after_legend)
        needed = self.info_box.winfo_reqheight() + sum(widget.winfo_reqheight() for widget in below)
        gaps = 8 + 8 + 14 + 14 + 6 + 14 + 6 + 2  # between and in the frames
        return needed + gaps + around + 3 * line <= self.frame.winfo_height() - 24 - self.heading.winfo_reqheight()

    def _table_size(self) -> tuple[int, int]:
        """The table's height without its rows, and that of a row."""
        line = int(ttk.Style(self.tree).lookup(self.tree.cget("style") or "Treeview", "rowheight") or 20)
        return self.tree.winfo_reqheight() - int(self.tree.cget("height")) * line, line

    def _build_now(self, shape, now, rows, lines) -> None:
        part, window = self.now_part, self.window
        for child in part.winfo_children():
            child.destroy()
        color = _STATION_COLORS[workbench_way.DEVICES] if not now.finished else _WHITE if now.step == "part" else _KEEP_TEXT
        heading = ttk.Label(part, font=window.bold_font, foreground=color)
        heading.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        bars, values = [], []
        for number, (name, share, _files, _size) in enumerate(rows, 1):
            ttk.Label(part, text=name, foreground="#999999").grid(row=number, column=0, sticky="w", padx=(0, 24), pady=2)
            canvas = None
            if share is not None:
                canvas = tk.Canvas(part, height=12, width=60, background=_BLACK, highlightthickness=1,
                                   highlightbackground=_GRAY, borderwidth=0)
                canvas.share = share
                canvas.grid(row=number, column=1, sticky="ew")
                canvas.bind("<Configure>", lambda event: self._draw_share(event.widget))
            label, amount = ttk.Label(part), ttk.Label(part)
            label.grid(row=number, column=1 if share is None else 2, sticky="w" if share is None else "e",
                       padx=(0, 24) if share is None else (24, 0))
            amount.grid(row=number, column=2 if share is None else 3, sticky="e", padx=(24, 0))
            bars.append((canvas, label, amount))
        for number, _line in enumerate(lines, len(rows) + 1):
            label, text = ttk.Label(part, foreground="#999999"), ttk.Label(part)
            label.grid(row=number, column=0, sticky="w", padx=(0, 24))
            text.grid(row=number, column=1, columnspan=3, sticky="w")
            values.append((label, text))
        self._now_drawn = shape, heading, bars, values

    @staticmethod
    def _draw_share(canvas) -> None:
        canvas.delete("all")
        color = _KEEP_TEXT if canvas.share >= 1 else _STATION_COLORS[workbench_way.DEVICES]
        canvas.create_rectangle(0, 0, round(canvas.winfo_width() * canvas.share), canvas.winfo_height(), fill=color, width=0)

    def _draw_bar(self) -> None:
        from workbench_devices import gigabytes, spaces

        device = self.device
        known = device is not None and device.online and device.total
        self.total.configure(text="   ".join(text for text in (gigabytes(device.total) if known else "",
                                                               device.target if device is not None else "") if text))
        full, after = spaces(device, self._now_here()) if known else (None, None)
        self._draw_space(self.bar, self.legend, full)
        self._draw_space(self.after_bar, self.after_legend, after)
        if after is None:
            self.after_title.grid_remove()
        else:
            self.after_title.grid()

    def _draw_space(self, canvas, frame, device) -> None:
        """How full the drive is, with what the colors mean; device None: nothing."""
        from workbench_devices import bar, legend

        canvas.delete("all")
        if device is None:
            canvas.grid_remove()
            frame.grid_remove()
            return
        canvas.grid()
        frame.grid()
        width, height = canvas.winfo_width(), canvas.winfo_height()
        own, others = bar(device)
        first = round(width * own) or (2 if device.own else 0)
        canvas.create_rectangle(0, 0, first, height, fill=_STATION_COLORS[workbench_way.DEVICES], width=0)
        canvas.create_rectangle(first, 0, first + round(width * others), height, fill="#777777", width=0)
        colors = (_STATION_COLORS[workbench_way.DEVICES], "#aaaaaa", _WHITE)
        labels = frame.winfo_children()
        if not labels:
            labels = [ttk.Label(frame, foreground=color) for color in colors]
            for label in labels:
                label.pack(side="left", padx=(0, 28))
        for label, mark, text in zip(labels, "■■□", legend(device)):
            label.configure(text=f"{mark} {text}")

    def refresh_buttons(self) -> None:
        profile, device = self.profile, self.device
        name = profile.name if profile is not None else ""
        self.next_button.configure(text=_with_key(tr("devices.update", name=name if len(name) <= 24 else name[:23] + "…"), "b"))
        self.button_row.show(self.next_button, profile is not None)
        busy = self.window._busy is not None or self.window._waiting
        self.edit_button.state(["!disabled"] if profile is not None and not busy else ["disabled"])
        self.next_button.state(["!disabled"] if device is not None and device.online and not busy else ["disabled"])

    def more_entries(self) -> list:
        window, there = self.window, self.profile is not None
        return [(tr("devices.games"), "Enter", self.open, there),
                (tr("devices.check"), "", self.check_again, there),
                (tr("way.open_folder"), "o", window._open_golden_folder, bool(self.device and self.device.online)),
                (tr("profile.delete"), tr("way.key_delete"), window.delete_profile, there),
                None, (tr("keys.short.cleanup_all"), "F12", window.confirm_delete, True),
                (tr("keys.short.all"), "F1", window.toggle_keys, True)]

    def set_busy(self, busy: bool) -> None:
        for widget in self.controls:
            if widget.winfo_exists():
                widget.state(["disabled"] if busy else ["!disabled"])
        if not busy:
            self.refresh_buttons()

    def show_scraping(self, _running: bool) -> None:
        """ScreenScraper is asked on the golden copy's page only."""

    def take(self, _take: bool) -> None:
        """x and k are for the games of a device."""
        self.window.status.set(tr("devices.take_hint"))

    def _double_click(self, event) -> str | None:
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell"):
            self.open()
            return "break"
        return None

    def open(self) -> None:
        """Enter: the games of the device; on a game the search found, with the cursor on it."""
        if self.window._golden_busy() or self.profile is None:
            return
        chosen = self.tree.selection()[0]
        at = chosen.removeprefix(self._key(self.profile) + "/") if self.tree.parent(chosen) else None
        self.window.open_device_games(self.profile, self.device, at)


class _GameGrid(ttk.Frame):
    """The games of the golden copy as cards with their picture (P5), a view of the list below: what is chosen and in
    which order the games stand belongs to the list. Only what is seen is drawn, and only its pictures are read, in
    the background; a page scrolled past asks for nothing more."""

    _WORKERS = 3
    _KEPT = 40_000_000  # so many pixels of pictures stay in the memory

    def __init__(self, panel: "GoldenGamesPanel", master):
        from workbench_games_page import Cards

        super().__init__(master)
        self.panel, self.window = panel, panel.window
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        canvas = self.canvas = tk.Canvas(self, background=_BLACK, borderwidth=0, highlightthickness=1,
                                         highlightbackground=_GRAY, highlightcolor=_GRAY, takefocus=True, width=10,
                                         height=10, yscrollincrement=1)
        canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=self._scrolled)
        self.groups: list = []
        self.cards = Cards(1, 1, 1, 1, 0).fill([])
        self.photos = OrderedDict()  # (path, width, height, dim) -> its picture, None if it cannot be shown
        self._pixels = 0
        self._wanted: list = []  # the pictures still to be read, those in sight first
        self._loading: set = set()
        self._running = 0
        self._spots: dict = {}  # picture -> where it goes on the page as drawn
        self._drawn = (0, 0)  # the heights drawn
        self._made_for = None
        self._job = None
        self._fonts()
        window = self.window
        for key, action in (("Left", lambda extend: self.step(extend, columns=-1)),
                            ("Right", lambda extend: self.step(extend, columns=1)),
                            ("Up", lambda extend: self.step(extend, rows=-1)),
                            ("Down", lambda extend: self.step(extend, rows=1)),
                            ("Prior", lambda extend: self.step(extend, rows=-self._page())),
                            ("Next", lambda extend: self.step(extend, rows=self._page())),
                            ("Home", lambda extend: self.step(extend, columns=-len(self.cards.places))),
                            ("End", lambda extend: self.step(extend, columns=len(self.cards.places)))):
            canvas.bind(f"<{key}>", lambda _event, action=action: action(False))
            canvas.bind(f"<Shift-{key}>", lambda _event, action=action: action(True))
        for key, steps in (("plus", 1), ("KP_Add", 1), ("minus", -1), ("KP_Subtract", -1)):
            canvas.bind(f"<{key}>", lambda _event, steps=steps: self.resize(steps))
        canvas.bind("<Return>", lambda _event: panel.open() or "break")
        canvas.bind("<KP_Enter>", lambda _event: panel.open() or "break")
        canvas.bind("<Button-1>", lambda event: self._clicked(event))
        canvas.bind("<Shift-Button-1>", lambda event: self._clicked(event, extend=True))
        canvas.bind("<Control-Button-1>", lambda event: self._clicked(event, toggle=True))
        canvas.bind("<Double-Button-1>", lambda event: self._clicked(event) and panel.open() or "break")
        canvas.bind("<MouseWheel>", self._wheel)
        if canvas.tk.call("tk", "windowingsystem") == "x11":  # there the wheel may come as buttons 4 and 5
            canvas.bind("<Button-4>", lambda _event: self._scroll(-1))
            canvas.bind("<Button-5>", lambda _event: self._scroll(1))
        window.bind_zoom(canvas)
        canvas.bind("<Configure>", lambda _event: self.later())
        canvas.bind("<Destroy>", lambda _event: self._gone())

    def _fonts(self) -> None:
        self.font = tkfont.nametofont("TkDefaultFont")
        self.small = tkfont.Font(**self.font.actual())  # kept: Tk forgets a font nobody holds
        self.small.configure(size=round(self.font.actual("size") * 0.85))

    def _gone(self) -> None:
        self._wanted = []
        if self._job is not None:
            self.window.root.after_cancel(self._job)
            self._job = None

    # Where the cards stand ----------------------------------------------------------------------

    def fill(self, groups) -> None:
        """groups: [(heading or None, [ids of the games])]."""
        self.groups, self._made_for = groups, None
        self.later()

    def _measure(self) -> bool:
        """Lays the cards out for the width, the font and the size chosen; False while nothing is shown."""
        from workbench_games_page import Cards
        from workbench_state import CARD_SIZES, load_card_size

        width = self.canvas.winfo_width() - 2
        if width < 40:
            return False
        line = self.font.metrics("linespace")
        size = load_card_size(self.window.settings_path)
        made_for = width, line, size
        if made_for == self._made_for:
            return True
        if self._made_for is not None and self._made_for[1] != line:
            self._fonts()
        self._made_for = made_for
        self.canvas.configure(scrollregion=(0, 0, width, 1))
        cards = Cards(width, CARD_SIZES[size] * self.font.measure("0"), 0, line + 12, 10)
        self.picture = round(cards.wide * 0.7)
        cards.height = self.picture + line + self.small.metrics("linespace") + 20
        self.cards = cards.fill(self.groups)
        self.canvas.configure(scrollregion=(0, 0, width, max(cards.total, self.canvas.winfo_height() - 2)))
        self.see(self.panel.tree.focus())
        return True

    def _page(self) -> int:
        return max(1, self.canvas.winfo_height() // (self.cards.height + self.cards.gap))

    def see(self, item) -> None:
        """Scrolls just so far that the whole card is in sight."""
        if item not in self.cards.places:
            return
        top = self.cards.rows[self.cards.places[item][0]][0]
        upper, height = self.canvas.canvasy(0), self.canvas.winfo_height()
        bottom = top + self.cards.height + self.cards.gap
        if bottom > upper + height:
            upper = bottom - height
        self.canvas.yview_scroll(round(min(upper, top - self.cards.gap) - self.canvas.canvasy(0)), "units")

    # Keys and mouse -----------------------------------------------------------------------------

    def step(self, extend: bool, columns: int = 0, rows: int = 0) -> str:
        item = self.cards.step(self.panel.tree.focus(), columns, rows)
        if item is not None:
            self.panel.choose(item, extend=extend)
        return "break"

    def _clicked(self, event, extend: bool = False, toggle: bool = False) -> bool | str:
        self.canvas.focus_set()
        item = self.cards.at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if item is None:
            return False
        self.panel.choose(item, extend=extend, toggle=toggle)
        return True

    def _wheel(self, event) -> str:
        return self._scroll(-event.delta / 120)

    def _scroll(self, steps: float) -> str:
        self.canvas.yview_scroll(round(steps * max(self.cards.height // 2, 40)), "units")
        return "break"

    def resize(self, steps: int) -> str:
        """+ and -: larger or smaller pictures; the program remembers it."""
        from workbench_state import CARD_SIZES, load_card_size, save_card_size

        path = self.window.settings_path
        now = load_card_size(path)
        size = max(0, min(len(CARD_SIZES) - 1, now + steps))
        if size != now:
            save_card_size(path, size)
            self.later()
        return "break"

    # Drawing ------------------------------------------------------------------------------------

    def _scrolled(self, first, last) -> None:
        self.scrollbar.set(first, last)
        top = self.canvas.canvasy(0)
        if top < self._drawn[0] or top + self.canvas.winfo_height() > self._drawn[1]:
            self.draw()  # at once: a page half drawn would flicker
        else:
            self._ask()

    def later(self) -> None:
        if self._job is None:
            self._job = self.window.root.after_idle(self._now)

    def _now(self) -> None:
        self._job = None
        if self.canvas.winfo_ismapped():
            self.draw()

    def draw(self) -> None:
        """The cards in sight and half a page around them."""
        if not self._measure():
            return
        canvas, cards = self.canvas, self.cards
        canvas.delete("all")
        self._spots = {}
        height = canvas.winfo_height()
        top = canvas.canvasy(0) - height // 2
        self._drawn = max(top, 0) if top > 0 else float("-inf"), top + 2 * height
        chosen, focus = set(self.panel.tree.selection()), self.panel.tree.focus()
        for upper, heading, items in cards.between(*self._drawn):
            if heading is not None:
                canvas.create_text(cards.gap, upper + 6, text=heading, anchor="nw", font=self.window.bold_font,
                                   fill=_CHANGED_TEXT)
            for column, item in enumerate(items):
                self._card(self.panel.games[item], cards.left(column), upper, item in chosen,
                           item == focus and len(chosen) > 1)
        if not cards.places:
            canvas.create_text(self._made_for[0] // 2, height // 3, text=tr("filter.nothing"), font=self.font,
                               fill=_LINE_COLOR, width=self._made_for[0] - 40, justify="center")
        self._ask()

    def _card(self, game, left: int, top: int, chosen: bool, cursor: bool) -> None:
        from workbench_games_page import card_facts

        canvas, wide = self.canvas, self.cards.wide
        out = game.locked or bool(game.reason)
        canvas.create_rectangle(left, top, left + wide, top + self.cards.height, width=2 if chosen else 1,
                                outline=_WHITE if cursor else _OUTDATED_TEXT if chosen else _GRAY,
                                fill=_SELECTED if chosen else "#161616")
        inner, line = left + 7, self.font.metrics("linespace")
        room, bottom = wide - 14, top + 7 + self.picture
        key = self._key(game, room, out)
        middle = left + wide // 2, top + 7 + self.picture // 2
        if key is None or self.photos.get(key, key) is None:  # none there, or none that can be shown
            canvas.create_rectangle(inner, top + 7, inner + room, bottom, outline=_GRAY, fill="#1c1c1c", dash=(4, 3))
            canvas.create_text(*middle, text=f"{game.name}\n\n{tr('golden.card.no_picture')}", font=self.small,
                               fill=_LIGHT_GRAY if out else _LINE_COLOR, width=room - 12, justify="center")
        elif key in self.photos:
            self.photos.move_to_end(key)
            canvas.create_image(*middle, image=self.photos[key])
        else:
            self._spots.setdefault(key, []).append((top, middle))
        grey = "#bbbbbb" if chosen else _LINE_COLOR
        beside = 0
        if game.verified and not self.panel.device:  # beside its name, not on its picture
            mark = self.window.check_mark()
            beside = mark.width()
            canvas.create_image(inner, bottom + 5 + line // 2, anchor="w", image=mark)
        canvas.create_text(inner + beside, bottom + 5, anchor="nw", font=self.font,
                           text=self._cut(game.name, self.font, room - beside), fill=grey if out else _WHITE)
        facts, players = card_facts(game)
        below = bottom + 7 + line
        beside = self.small.measure(players) + 8 if players else 0
        canvas.create_text(inner, below, anchor="nw", font=self.small, text=self._cut(facts, self.small, room - beside),
                           fill=_OUTDATED_TEXT if game.leaving and not out and not chosen else grey if out else "#bbbbbb")
        if players:
            canvas.create_text(inner + room, below, anchor="ne", font=self.small, text=players, fill="#bbbbbb")

    def _key(self, game, width: int, dim: bool):
        from workbench_games_page import card_picture

        path = card_picture(game, self.panel.golden)
        return None if path is None else (path, width, self.picture, dim)

    @staticmethod
    def _cut(text: str, font, room: int) -> str:
        if font.measure(text) <= room:
            return text
        low, high = 0, len(text)
        while low < high:  # the longest beginning that fits
            middle = (low + high + 1) // 2
            low, high = (middle, high) if font.measure(text[:middle].rstrip() + "…") <= room else (low, middle - 1)
        return text[:low].rstrip() + "…"

    # The pictures -------------------------------------------------------------------------------

    def _ask(self) -> None:
        """Wants the pictures drawn as empty places, those in sight first; what was wanted before is forgotten."""
        top = self.canvas.canvasy(0)
        middle = top + self.canvas.winfo_height() / 2
        missing = [key for key in self._spots if key not in self.photos and key not in self._loading]
        self._wanted = sorted(missing, key=lambda key: abs(self._spots[key][0][0] + self.cards.height / 2 - middle))
        while self._running < min(self._WORKERS, len(self._wanted)):
            self._running += 1
            self.window._aside(self._work, self._take)

    def _work(self, hand_over) -> None:
        """In a thread: one picture after the other, until none is wanted any more."""
        from workbench_gameview import load_picture

        while True:
            try:
                key = self._wanted.pop(0)
            except IndexError:
                hand_over(None)
                return
            self._loading.add(key)
            hand_over((key, load_picture(*key)))

    def _take(self, answer) -> None:
        if answer is None:
            self._running -= 1
            if self._wanted and self.winfo_exists():
                self._ask()
            return
        key, data = answer
        self._loading.discard(key)
        if not self.winfo_exists():
            return
        photo = None
        if data is not None:
            try:
                photo = tk.PhotoImage(master=self.window.root, data=data)
                factor = max(-(-photo.width() // key[1]), -(-photo.height() // key[2]), 1)
                if factor > 1:  # only without Pillow
                    photo = photo.subsample(factor)
            except tk.TclError:
                photo = None
        self.photos[key] = photo
        if photo is None:
            self.later()
            return
        self._pixels += photo.width() * photo.height()
        for _top, middle in self._spots.get(key, ()):
            self.canvas.create_image(*middle, image=photo)
        for old in list(self.photos):  # the ones not seen for the longest time go
            if self._pixels <= self._KEPT:
                break
            if old not in self._spots and old != key:
                gone = self.photos.pop(old)
                self._pixels -= gone.width() * gone.height() if gone is not None else 0


class GoldenGamesPanel:
    """Enter on a folder of the golden copy: its games as cards with their pictures or as a list in columns (name,
    media, description, size, rating, players, year; a click on a heading sorts by it, a second one the other way
    round). The list always holds the games shown and what is chosen; the pictures are a view of it. Enter or a
    double click shows a game; g or Esc go back to the folders, o opens the folder."""

    kind = "golden"
    _COLUMNS = ("media", "desc", "size", "rating", "players", "year", "on_device")
    _FIRST_DOWN = ("media", "desc", "size", "rating", "players")  # the most or best first; name and year ascending

    def __init__(self, window: "ReviewWindow", page, golden: Path | None):
        self.window = window
        self.page = page
        self.folder = page.folder  # for o
        self.golden = golden
        self.platform = getattr(page, "platform", None)
        self.platform_name = page.name
        self.device = page.device  # the games of a device, of all platforms
        self.versions = None  # the platform's files in the collection, once a game's view asked for them
        self.games = {f"{game.folder}/{game.file}": game for game in page.games}
        self.sort_column, self.sort_descending = "name", False
        self.changed = False  # a game was locked or freed: the profile's figures are counted again
        self.from_hit = False  # the view of a game the search found lies on it (Merkliste 253)
        self.view = load_games_view(window.settings_path)
        self.unknown = 0  # so many games no filter could judge
        self._anchor = None  # where a choice of several games began
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        color = self._color = _STATION_COLORS[workbench_way.DEVICES if self.device else workbench_way.GOLDEN]
        ttk.Label(heading, text=f'{workbench_way.title(workbench_way.DEVICES)} › {page.title}' if self.device
                  else page.title, font=window.bold_font, foreground=color).pack(side="left")
        self.count = ttk.Label(heading, foreground=_LINE_COLOR)
        self.count.pack(side="left", padx=(16, 0))
        row = self.button_row = _FlowRow(heading)  # what does not fit moves to a further line
        row.pack(side="left", fill="x", expand=True)
        self.version_button = ttk.Button(row, text=_with_key(tr("version.button"), "t"), command=window.other_version)
        self.lock_button = ttk.Button(row, command=lambda: self.lock(not self._all_out()))
        self.take_button = ttk.Button(row, text=_with_key(tr("devices.take"), "k"), command=lambda: self.lock(False))
        self.leave_button = ttk.Button(row, text=_with_key(tr("devices.leave"), "x"), command=lambda: self.lock(True))
        self.more_button = _MoreButton(row, self.more_entries)
        self.next_button = ttk.Button(row)
        for widget in (self.version_button, self.lock_button, self.take_button, self.leave_button, self.more_button,
                       self.next_button):
            row.add(widget)
        for widget in (self.version_button, self.lock_button):
            row.show(widget, not self.device)
        for widget in (self.take_button, self.leave_button):
            row.show(widget, self.device)
        self.summary = ttk.Label(frame, text=self.summary_text(), foreground=_CHANGED_TEXT, justify="left")
        if not self.device:
            self.summary.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        frame.bind("<Configure>", lambda event: self.summary.configure(wraplength=max(event.width - 40, 200))
                   if event.widget is frame else None)
        tree = self.tree = ttk.Treeview(frame, columns=self._COLUMNS, selectmode="extended")
        font = tkfont.nametofont("TkDefaultFont")
        names = [game.name for game in page.games] or [""]
        self._marks_shown = not self.device and any(game.verified is not None for game in page.games)
        room = window.check_mark(False).width() if self._marks_shown else 0
        tree.column("#0", width=min(max(font.measure(name) for name in names) + 48 + room, 520), minwidth=160,
                    stretch=True)
        tree.heading("#0", anchor="w", command=lambda: self.sort_by("name"))
        sample = {"media": "999", "desc": "✓", "size": "999.999 KB", "rating": "★★★★½", "players": "1-4",
                  "year": "1999", "on_device": max((tr(f"devices.game.{name}") for name in (
                      "goes", "new", "locked", "hand_out", "rating", "double")), key=len)}
        if self.device:
            self.tree.configure(displaycolumns=("year", "rating", "size", "on_device"))
        for column in self._COLUMNS:
            anchor = "center" if column == "desc" else "w" if column in ("players", "on_device") else "e"
            tree.heading(column, anchor=anchor, command=lambda column=column: self.sort_by(column))
            width = max(font.measure(self._title(column) + " ▼"), font.measure(sample[column])) + 28
            tree.column(column, width=width, anchor=anchor, stretch=False)
        tree.tag_configure("folder", font=window.bold_font, foreground=color)
        tree.tag_configure("out", foreground=_LINE_COLOR)  # the device does not get it
        tree.tag_configure("new", foreground=_OUTDATED_TEXT)  # comes with the next export
        tree.tag_configure("locked", foreground=_LOCKED_TEXT, font=window.italic_font)  # locked by hand (Merkliste 29)
        tree.tag_configure("leaving", foreground=_OUTDATED_TEXT)  # another version of it comes at the next F12
        tree.grid(row=2, column=0, sticky="nsew")
        scrollbar = self.scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=2, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)
        self.grid = _GameGrid(self, frame)
        self.grid.grid(row=2, column=0, columnspan=2, sticky="nsew")
        tree.bind("<Return>", lambda _event: self.open() or "break")
        tree.bind("<Double-Button-1>", self._double_click)
        tree.bind("<Shift-Up>", lambda _event: self._step(-1))
        tree.bind("<Shift-Down>", lambda _event: self._step(1))
        tree.bind("<<TreeviewSelect>>", lambda _event: self._chosen())
        for widget in (tree, self.grid.canvas):  # before the window's a, which scans
            for key in ("a", "A"):
                widget.bind(f"<Control-{key}>", lambda _event: self.choose_all())
        self.show_view(self.view)
        self.show()

    def mark_of(self, game):
        """Before a game of the golden copy: the mark of a verified one, its room, or nothing without a list."""
        return self.window.check_mark(bool(game.verified)) if self._marks_shown else ""

    # Pictures or list -----------------------------------------------------------------------------

    def show_view(self, view: str) -> None:
        """The games as pictures or as a list, with the same games chosen; the program remembers it."""
        if view != self.view:
            save_games_view(self.window.settings_path, view)
        self.view = view
        if view == PICTURES:
            self.tree.grid_remove()
            self.scrollbar.grid_remove()
            self.grid.grid()
            self.grid.later()
        else:
            self.grid.grid_remove()
            self.tree.grid()
            self.scrollbar.grid()
            if self.tree.focus():
                self.tree.see(self.tree.focus())

    def focus_list(self) -> None:
        """The keyboard goes to what is shown, the pictures or the list, at the game chosen."""
        if self.view == PICTURES:
            self.grid.canvas.focus_set()
            self.grid.see(self.tree.focus())
            self.grid.later()
        else:
            self.tree.focus_set()

    # What is chosen -------------------------------------------------------------------------------

    def cursor(self) -> str | None:
        """The row of the game keys work on that take a single one."""
        chosen, focus = self.tree.selection(), self.tree.focus()
        return focus if focus in chosen else chosen[0] if chosen else None

    def selected(self):
        return self.games.get(self.cursor())

    def selected_games(self) -> list:
        """All games chosen, in the order shown."""
        return [self.games[item] for item in self.tree.selection() if item in self.games]

    def choose(self, item: str, extend: bool = False, toggle: bool = False) -> None:
        """This game alone; extend: all from where the choice began up to it; toggle: this one more or less."""
        tree, order = self.tree, self.order
        if extend and self._anchor in order:
            first, last = sorted((order.index(self._anchor), order.index(item)))
            tree.selection_set(order[first:last + 1])
        elif toggle and tree.selection() != (item,):
            tree.selection_toggle(item)
            self._anchor = item
        else:
            tree.selection_set(item)
            self._anchor = item
        tree.focus(item)
        if self.view == PICTURES:
            self.grid.see(item)
        else:
            tree.see(item)
        self._chosen()

    def choose_all(self) -> str:
        if self.order:
            self.tree.selection_set(self.order)
            self._chosen()
        return "break"

    def _step(self, step: int) -> str:
        """Shift with an arrow in the list."""
        item = self.tree.focus()
        if item in self.order:
            if self._anchor not in self.order:
                self._anchor = item
            self.choose(self.order[max(0, min(len(self.order) - 1, self.order.index(item) + step))], extend=True)
        return "break"

    def _chosen(self) -> None:
        chosen = self.tree.selection()
        if len(chosen) == 1:
            self._anchor = chosen[0]
        if self.view == PICTURES:
            self.grid.later()
        self.refresh_buttons()

    def _all_out(self) -> bool:
        """Whether all chosen games are locked (with a profile: left out): then the button brings them back."""
        games = self.selected_games()
        return bool(games) and all(game.locked if self.page.selection is None else game.reason for game in games)

    def look_at(self, game) -> None:
        """The versions of a game are read per platform; on the page of a device that is the game's own."""
        golden = self.window.golden_panel
        if self.device and golden is not None and game.folder in golden.rows:
            platform = golden.rows[game.folder].platform
            if platform != self.platform:
                self.platform, self.versions = platform, None

    def show_going(self) -> None:
        """The status line of a device's page: how much goes along."""
        from workbench_devices import going_text

        self.window.status.set(" · ".join(going_text(self.page)))

    def as_rules(self) -> None:
        """What k and x said about the chosen games is taken back."""
        from workbench_profiles import choose_by_hand

        games = [game for game in self.selected_games() if game.choice is not None and game.choice.by_hand is not None]
        if games:
            choose_by_hand(self.window.collection_root, self.page.selection, [game.choice for game in games], None)
            for game in games:
                game.reason = game.choice.reason
            self.changed = True
            self.show()
        self.window.status.set(tr("devices.as_rules_done", games=workbench_way.counted("way.games", len(games))))

    def _rows(self) -> list:
        """The golden copy's folders of this platform, on the page below this one; none if that is the overview."""
        golden = self.window.golden_panel
        return [] if golden is None else [row for row in golden.rows.values() if row.platform == self.platform]

    def refresh_buttons(self) -> None:
        window, games = self.window, self.selected_games()
        out, profile = self._all_out(), self.page.selection is not None
        self.lock_button.configure(text=_with_key(tr(
            ("golden.bring_in" if out else "golden.leave_out") if profile else
            "golden.free" if out else "golden.lock"), "k" if out else "x"))
        self.lock_button.state(["!disabled"] if games else ["disabled"])
        self.version_button.state(["!disabled"] if len(games) == 1 else ["disabled"])
        for button in (self.take_button, self.leave_button):
            button.state(["!disabled"] if games else ["disabled"])
        text = workbench_filter.shown_count(len(self.order), self._all())
        if len(games) > 1:
            text += " · " + tr("golden.games.chosen", count=_count(len(games)))
        self.count.configure(text=text)
        if self.device:
            device = window.golden_panel.device if window.golden_panel is not None else None
            self.next_button.configure(text=_with_key(tr("devices.update_this"), "b"),
                                       style=_PRIMARY[workbench_way.DEVICES], command=window._export_key)
            self.next_button.state(["!disabled"] if device is not None and device.online else ["disabled"])
            return
        rows = self._rows()
        self.button_row.show(self.next_button, bool(rows))
        if any(row.state in ("outdated", "scraped") for row in rows):
            self.next_button.configure(text=_with_key(tr("keys.short.cleanup_all"), "F12"),
                                       style=_PRIMARY[workbench_way.GOLDEN], command=window.confirm_delete)
        else:
            self.next_button.configure(text=_with_key(tr("profile.export").rstrip("."), "b"),
                                       style=_PRIMARY[workbench_way.DEVICES], command=window._export_key)

    def more_entries(self) -> list:
        window, one = self.window, len(self.selected_games()) == 1
        arrow = " ▼" if self.sort_descending else " ▲"
        columns = [column for column in self._COLUMNS if self.device or column != "on_device"]
        sort = [(self._title(column) + (arrow if column == self.sort_column else ""), "",
                 lambda column=column: self.sort_by(column), True) for column in ("name", *columns)]
        pictures = self.view == PICTURES
        by_hand = any(game.choice is not None and game.choice.by_hand is not None for game in self.selected_games())
        return [*([(tr("devices.as_rules"), "", self.as_rules, by_hand),
                   (tr("version.button"), "t", window.other_version, one), None] if self.device else []),
                (tr("golden.sort"), "", sort, bool(self.order)),
                (tr("golden.select_all"), tr("golden.select_all_key"), self.choose_all, bool(self.order)),
                None,
                (tr("golden.card.larger"), "+", lambda: self.grid.resize(1), pictures),
                (tr("golden.card.smaller"), "-", lambda: self.grid.resize(-1), pictures),
                None,
                (tr("profile.edit"), "e", window._edit_key, one),
                (tr("filename.title"), "F2", self.rename_file, one),
                (tr("number.title"), "#", self.number, one),
                (tr("way.open_folder"), "o", window._open_golden_folder, True),
                None, (tr("keys.short.all"), "F1", window.toggle_keys, True)]

    def searched(self) -> None:
        """Something else is typed, or another filter chosen."""
        self.show()
        if self.unknown or not self.device:
            self.window.status.set(workbench_filter.with_unknown(
                workbench_filter.shown_count(len(self.order), self._all()), self.unknown) if self.unknown else "")
        else:
            self.show_going()

    def _all(self) -> int:
        """How many games the page has; of a device those of its platforms."""
        if not self.device or self.window.filters["device"].platform or len(self.order) > self._own:
            return len(self.games)
        return self._own

    def summary_text(self) -> str:
        """The fields of each folder on a line of its own: "Ordner nes   Spieldateien: 2 · Größe: 3 KB ..."."""
        lines: list[str] = []
        for block in self.page.blocks:
            if block[0] == "heading":
                lines.append(block[1] + "  ")
            elif block[0] == "field" and block[1] != tr("golden.view.folder"):  # the path stands in the title
                value = block[2]
                if block[1] == tr("golden.view.state"):  # another version chosen here makes it outdated
                    value = next((tr(f"overview.golden.{row.state}") for row in self._rows() if row.state), value)
                part = f"{block[1]}: {value}"
                lines[-1] += ("  " if lines[-1].endswith("  ") else " · ") + part
            elif block[0] == "note":
                lines.append(block[1])
        return "\n".join(line.strip() for line in lines)

    @staticmethod
    def _title(column: str) -> str:
        if column in ("media", "desc"):
            return tr(f"golden.column.{column}")
        if column == "on_device":
            return tr("devices.column.on_device")
        return tr("window.column.title" if column == "name" else f"window.column.{column}")

    def show(self) -> None:
        """The games in the order chosen; a game of a platform with several folders below its folder."""
        from workbench_devices import game_text, goes_along
        from workbench_games_page import neighbour, visible_games
        from workbench_golden import sort_games

        tree = self.tree
        chosen, focus, before = tree.selection(), tree.focus(), getattr(self, "order", [])
        tree.delete(*tree.get_children())
        shown, self.unknown = visible_games(self.games.values(), self.window.games_search.get(),
                                            self.window.filters["device" if self.device else "games"], self.device)
        self._own = sum(game.reason != "platform" for game in self.games.values()) if self.device else 0
        games = sort_games(shown, self.sort_column, self.sort_descending)
        folders = sorted({game.folder for game in games}, key=str.casefold)
        parents = {}
        for folder in folders if len(folders) > 1 else []:
            parents[folder] = tree.insert("", "end", "*folder*" + folder, text=folder, tags=("folder",), open=True)
        self.order = []
        groups = {folder: [] for folder in folders}
        for game in games:
            facts = game.facts()
            item = f"{game.folder}/{game.file}"
            tags = ("locked",) if game.locked else ("out",) if game.reason else ("leaving",) if game.leaving else ()
            name, on_device = game.name, ""
            if self.device:
                on_device, goes = game_text(game), goes_along(game)
                name = ("✓ " if goes else "    ") + name
                tags = () if goes and not game.on_device else ("new",) if goes else tags
            tree.insert(parents.get(game.folder, ""), "end", item, text=name, tags=tags, image=self.mark_of(game),
                        values=(_count(game.media_count) if game.media_count else "–", "✓" if game.described else "",
                                format_kb(game.size) + _CELL_GAP, facts["rating"] + _CELL_GAP, facts["players"],
                                facts["year"] + _CELL_GAP, on_device))
            groups[game.folder].append(item)
        self.order = [item for folder in folders for item in groups[folder]]
        self.grid.fill([(folder if len(folders) > 1 else None, groups[folder]) for folder in folders])
        arrow = " ▼" if self.sort_descending else " ▲"
        for column in ("name", *self._COLUMNS):
            text = self._title(column) + (arrow if column == self.sort_column else "")
            tree.heading("#0" if column == "name" else column, text=text + (_CELL_GAP if column in (
                "media", "size", "rating", "year") else ""))
        chosen = [item for item in chosen if item in self.games and tree.exists(item)]
        focus = focus if focus in chosen else chosen[0] if chosen else neighbour(self.order, before, focus)
        if focus is not None:
            tree.selection_set(chosen or [focus])
            tree.focus(focus)
            tree.see(focus)
            self.grid.see(focus)
        self.refresh_buttons()

    def sort_by(self, column: str) -> None:
        """A click on a heading: sorts by it (name and year ascending, the others most or best first); a second
        click turns the order round."""
        if column == self.sort_column:
            self.sort_descending = not self.sort_descending
        else:
            self.sort_column, self.sort_descending = column, column in self._FIRST_DOWN
        self.show()

    def highlight(self, item: str) -> None:
        if self.tree.exists(item):
            self.tree.update_idletasks()  # the list has its height
            self.choose(item)

    def lock(self, locked: bool) -> None:
        """x locks the chosen games (no export takes them, Merkliste 29), k frees them again; with a profile chosen x
        leaves them out of the profile and k brings them in (Merkliste 153)."""
        from workbench_games_page import take_games

        games = self.selected_games()
        if not games:
            return
        changed, text = take_games(self.window.collection_root, self.page, games, not locked)
        if changed:
            self.changed = True
            self.show()
        self.window.status.set(text)

    def rename_file(self) -> None:
        """F2: the name the chosen game's file gets in the golden copy (Merkliste 94). Only planned; the next F12
        renames it there, the collection stays as it is. An empty name takes it back."""
        from workbench_golden import plan_file_name

        game = self.selected()
        if game is None:
            return
        title = tr("filename.title")
        ok, new = self.window.ask("question", title, tr("filename.prompt", name=game.file),
                                  (("dialog.ok", True), ("settings.cancel", False)), True, text=game.file)
        if not ok or new is None or new.strip() == game.file:
            self.window.status.set(tr("rename.cancelled"))
            return
        problem = plan_file_name(self.window.collection_root, game, new)
        if problem:
            messagebox.showinfo(title, problem, parent=self.window.root)
            return
        self.window.status.set(tr("filename.planned", old=game.file, new=new.strip()) if new.strip()
                               else tr("filename.taken_back", old=game.file))

    def number(self) -> None:
        """#: the list number in front of the name stays or goes, for this game or all of its folder in the
        collection (Merkliste 146). Only planned; the next F12 does it."""
        from workbench_numbers import apply_choice, choice_question, number_choice

        game = self.selected()
        if game is None:
            return
        root = self.window.collection_root
        choice = number_choice(root, game, self.window.config_loader())
        if choice is None:
            self.window.status.set(tr("number.none", name=game.file))
            return
        text, buttons = choice_question(game, choice)
        answer = self.window.ask("question", tr("number.title"), text, buttons, "game")
        if answer is None:
            self.window.status.set(tr("number.cancelled"))
            return
        self.window.status.set(apply_choice(root, game, choice, answer))
        self.focus_list()

    def _double_click(self, event) -> str | None:
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell"):
            self.open()
            return "break"
        return None

    def open(self) -> None:
        game = self.selected()
        if game is not None:
            self.window.open_golden_game(game)


class ProfileForm:
    """A profile's form in place of the golden copy's rows: name, device, platforms, console years, genres and
    a size; Save (Ctrl+S) or Cancel (Esc)."""

    def __init__(self, window: "ReviewWindow", profile, folders: list[str]):
        from workbench_export import backend_label
        from workbench_genres import genre_name
        from workbench_platforms import BACKENDS, media_root
        from workbench_profiles import genre_items

        self.window = window
        self.choosing = None  # the folder choice of a target folder while it is open (Merkliste 112)
        self.old_name = profile.name if profile is not None else None
        self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)
        # The title above and Save and Cancel below stay; the fields between them scroll (Merkliste 118).
        self.area = _ScrollArea(self.frame)
        self.area.grid(row=1, column=0, sticky="nsew")
        frame = self.area.inner
        # Platforms and genres side by side on the left, each as wide as its longest entry; the free room stays
        # on the right (Merkliste 34: on a large screen they stood far apart).
        frame.columnconfigure(4, weight=1)
        frame.rowconfigure(4, weight=1)
        title = tr("profile.form_edit", name=profile.name) if profile is not None else tr("profile.form_new")
        ttk.Label(self.frame, text=title, font=window.bold_font,
                  foreground=_STATION_COLORS[workbench_way.DEVICES]).grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        self.name = tk.StringVar(frame, profile.name if profile is not None else "")
        fields = ttk.Frame(frame)  # before the device's list: made later, the frame would hide it
        fields.grid(row=1, column=0, columnspan=5, sticky="w")
        self.backends = list(BACKENDS)
        self.backend = ttk.Combobox(fields, width=30, state="readonly", values=[backend_label(name) for name in self.backends])
        self.backend.current(self.backends.index(profile.backend) if profile is not None and profile.backend
                             in self.backends else 0)
        self.year_from = tk.StringVar(frame, str(profile.year_from) if profile is not None and profile.year_from else "")
        self.year_to = tk.StringVar(frame, str(profile.year_to) if profile is not None and profile.year_to else "")
        size = profile.max_bytes / 1024 ** 3 if profile is not None and profile.max_bytes else None
        self.size = tk.StringVar(frame, f"{size:g}" if size else "")
        self.stars = tk.StringVar(frame, f"{profile.min_stars:g}" if profile is not None and profile.min_stars else "")
        entries = []
        label_width = tkfont.nametofont("TkDefaultFont").measure("0" * 30)  # longer ones wrap: the fields stay in view
        for row, (label, widget) in enumerate((
                ("profile.field.name", ttk.Entry(fields, textvariable=self.name, width=32)),
                ("profile.field.backend", self.backend))):
            ttk.Label(fields, text=tr(label), wraplength=label_width).grid(row=row, column=0, sticky="w", pady=3)
            widget.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=3)
            entries.append(widget)
        years = ttk.Frame(fields)
        ttk.Label(fields, text=tr("profile.field.years"), wraplength=label_width).grid(row=2, column=0, sticky="w",
                                                                                       pady=3)
        years.grid(row=2, column=1, sticky="w", padx=(12, 0), pady=3)
        for variable in (self.year_from, self.year_to):
            entry = ttk.Entry(years, textvariable=variable, width=8)
            entry.pack(side="left", padx=(0, 8))
            entries.append(entry)
        ttk.Label(fields, text=tr("profile.field.size"), wraplength=label_width).grid(row=3, column=0, sticky="w",
                                                                                      pady=3)
        size_entry = ttk.Entry(fields, textvariable=self.size, width=10)
        size_entry.grid(row=3, column=1, sticky="w", padx=(12, 0), pady=3)
        entries.append(size_entry)
        ttk.Label(fields, text=tr("profile.field.stars"), wraplength=label_width).grid(row=4, column=0, sticky="w",
                                                                                       pady=3)
        stars_entry = ttk.Entry(fields, textvariable=self.stars, width=10)
        stars_entry.grid(row=4, column=1, sticky="w", padx=(12, 0), pady=3)
        entries.append(stars_entry)
        from workbench_profiles import PROFILE_METADATA

        ttk.Label(fields, text=tr("profile.field.metadata"), wraplength=label_width).grid(row=5, column=0, sticky="w",
                                                                                          pady=3)
        wanted = ttk.Frame(fields)
        wanted.grid(row=5, column=1, sticky="w", padx=(12, 0), pady=3)
        self.metadata = {}
        for number, name in enumerate(PROFILE_METADATA):  # in rows of three, so that a narrow window shows all
            self.metadata[name] = tk.BooleanVar(frame, profile is not None and name in profile.metadata)
            check = ttk.Checkbutton(wanted, text=tr(f"profile.metadata.{name}"), variable=self.metadata[name])
            check.grid(row=number // 3, column=number % 3, sticky="w", padx=(0, 10))
            entries.append(check)
        from workbench_profiles import TRANSFERS  # what goes to the target where a game has it (164)

        ttk.Label(fields, text=tr("profile.field.transfer"), wraplength=label_width).grid(row=6, column=0, sticky="w",
                                                                                          pady=3)
        going = ttk.Frame(fields)
        going.grid(row=6, column=1, sticky="w", padx=(12, 0), pady=3)
        self.transfer = {}
        for number, name in enumerate(TRANSFERS):
            self.transfer[name] = tk.BooleanVar(frame, profile is None or name not in profile.leave_out)
            check = ttk.Checkbutton(going, text=tr(f"profile.transfer.{name}"), variable=self.transfer[name])
            check.grid(row=number // 3, column=number % 3, sticky="w", padx=(0, 10))
            entries.append(check)
        from workbench_profiles import CHECKED, DOUBLES  # a game there several times: all, the larger, the smaller (155)

        ttk.Label(fields, text=tr("profile.field.doubles"), wraplength=label_width).grid(row=7, column=0, sticky="w",
                                                                                         pady=3)
        self.doubles = ttk.Combobox(fields, width=30, state="readonly",
                                    values=[tr(f"profile.doubles.{name}") for name in ("both", *DOUBLES)])
        self.doubles.current(DOUBLES.index(profile.doubles) + 1 if profile is not None and profile.doubles in DOUBLES
                             else 0)
        self.doubles.grid(row=7, column=1, sticky="w", padx=(12, 0), pady=3)
        entries.append(self.doubles)
        ttk.Label(fields, text=tr("profile.field.checked"), wraplength=label_width).grid(row=8, column=0, sticky="w",
                                                                                         pady=3)
        self.checked = ttk.Combobox(fields, width=30, state="readonly",
                                    values=[tr(f"profile.checked.{name}") for name in ("all", *CHECKED)])
        self.checked.current(CHECKED.index(profile.checked) + 1 if profile is not None and profile.checked in CHECKED
                             else 0)
        self.checked.grid(row=8, column=1, sticky="w", padx=(12, 0), pady=3)
        entries.append(self.checked)
        self.composed = tk.BooleanVar(frame, profile is None or profile.composed)  # one picture (323)
        composed_label = ttk.Label(fields, text=tr("profile.field.composed"), wraplength=label_width)
        composed_label.grid(row=9, column=0, sticky="w", pady=3)
        composed_check = ttk.Checkbutton(fields, text=tr("profile.composed"), variable=self.composed)
        composed_check.grid(row=9, column=1, sticky="w", padx=(12, 0), pady=3)
        entries.append(composed_check)
        self.composed_row = (composed_label, composed_check)
        # Where the export goes (Merkliste 35): empty for Targets; an SD card's ROMs, ES-DE's folder for Android
        self.games_dir = tk.StringVar(frame, (profile.games_dir or "") if profile is not None else "")
        self.esde_dir = tk.StringVar(frame, (profile.esde_dir or "") if profile is not None else "")
        for row, (key, variable, default) in enumerate((
                ("profile.field.games_dir", self.games_dir, "Targets/…/ROMs"),
                ("profile.field.esde_dir", self.esde_dir, f"Targets/…/{media_root(self.backends[self.backend.current()])}")), 10):
            label = ttk.Label(fields, text=tr(key, default=default), wraplength=label_width)
            label.grid(row=row, column=0, sticky="w", pady=3)
            place = ttk.Frame(fields)
            place.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=3)
            entry = ttk.Entry(place, textvariable=variable, width=44)
            entry.pack(side="left")
            entries.append(entry)
            ttk.Button(place, text=tr("profile.choose_folder"),
                       command=lambda variable=variable: self._choose_folder(variable)).pack(side="left", padx=(8, 0))
        self.esde_label = label  # the last one: its folder is another for muOS than for Android (Merkliste 193)
        self.backend.bind("<<ComboboxSelected>>", lambda _event: self._other_device())
        for widget in entries:  # what is typed stays text: the window's keys do not act here
            widget.bindtags((str(widget), widget.winfo_class(), "all"))
            widget.bind("<Escape>", lambda _event: window.leave_profile_form() or "break")
            widget.bind("<Control-s>", lambda _event: window.save_profile() or "break")
        ttk.Label(frame, text=tr("profile.field.platforms")).grid(row=3, column=0, columnspan=2, sticky="w",
                                                                    pady=(10, 4))
        ttk.Label(frame, text=tr("profile.field.genres"), wraplength=520).grid(row=3, column=2, columnspan=3, sticky="w",
                                                                 pady=(10, 4), padx=(16, 0))
        self.platforms = self._check_tree(frame, 4, 0, [(name, name, "") for name in folders],
                                          {name.casefold() for name in (profile.platforms if profile else [])},
                                          tr("profile.field.platforms"))
        items = [(str(number), genre_name(number), str(main) if main else "") for number, main in genre_items()]
        self.genres = self._check_tree(frame, 4, 2, items, {str(number) for number in (profile.genres if profile else [])})
        buttons = self.buttons = ttk.Frame(self.frame)
        buttons.grid(row=2, column=0, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text=tr("profile.save"), command=window.save_profile).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text=tr("settings.cancel"), command=window.leave_profile_form).pack(side="left")
        for widget in (*entries, self.platforms, self.genres):
            window.bind_zoom(widget)
        self.area.watch()
        self._labels = fields.grid_slaves(column=0)
        self._beside = fields.grid_slaves(column=1)
        self._other_device()  # after the two lists above: a row that is hidden is in no list of the grid
        self.area.bind("<Configure>", lambda _event: self._wrap_labels(), add="+")
        entries[0].focus_set()
        self.saved = self.state()  # as the profile is stored: Cancel and Esc ask if it was changed (Merkliste 151)

    def _other_device(self) -> None:
        """What depends on the chosen device: ES-DE's folder is another for muOS, and only a device with a single
        picture per game offers to put it together."""
        from workbench_platforms import media_root
        from workbench_profiles import one_picture

        backend = self.backends[self.backend.current()]
        self.esde_label.configure(text=tr("profile.field.esde_dir", default=f"Targets/…/{media_root(backend)}"))
        for widget in self.composed_row:
            widget.grid() if one_picture(backend) else widget.grid_remove()

    def _wrap_labels(self) -> None:
        """The labels get the room the fields beside them leave, so that a narrow window cuts no field off."""
        zero = tkfont.nametofont("TkDefaultFont").measure("0")
        beside = max(widget.winfo_reqwidth() for widget in self._beside) + 12
        room = self.area.winfo_width() - self.area.scrollbar.winfo_reqwidth() - 8 - beside
        for label in self._labels:
            label.configure(wraplength=max(zero * 24, min(zero * 52, room)))

    def state(self) -> tuple:
        """All fields as they stand."""
        return (*(variable.get() for variable in (self.name, self.year_from, self.year_to, self.size, self.stars,
                                                  self.games_dir, self.esde_dir, *self.metadata.values(),
                                                  *self.transfer.values())),
                self.backend.current(), self.doubles.current(), self.checked.current(),
                self.composed.get(), frozenset(self.platforms.checked), frozenset(self.genres.checked))

    def _check_tree(self, frame, row: int, column: int, items, checked: set, heading: str = ""):
        """A list with a check mark per entry: a click or Space ticks or unticks it."""
        # at least six rows, more with the room there is: the form scrolls only when that does not fit either
        tree = ttk.Treeview(frame, show="tree", selectmode="browse", height=6)
        tree.grid(row=row, column=column, sticky="nsew", padx=(16, 0) if column else (0, 0))
        font = tkfont.nametofont("TkDefaultFont")
        nested = any(parent for _key, _name, parent in items)
        # as wide as the longest entry with its check mark (and the indent of a sub genre), plus a margin
        # and never narrower than its heading, which would otherwise push the lists apart
        tree.column("#0", width=max(max([font.measure("☑ " + name) for _key, name, _parent in items] or [160])
                                    + (60 if nested else 30) + 24, font.measure(heading)), stretch=False)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scrollbar.grid(row=row, column=column + 1, sticky="nsw")
        tree.configure(yscrollcommand=scrollbar.set)
        tree.checked = set()
        tree.names = {}
        for key, name, parent in items:
            tree.names[key] = name
            tree.insert(parent, "end", key, text=name, open=False)
            if key.casefold() in checked or key in checked:
                tree.checked.add(key)
            self._mark(tree, key)

        def toggle(_event=None) -> str:
            item = tree.focus()
            if item:
                tree.checked.symmetric_difference_update({item})
                self._mark(tree, item)
            return "break"

        tree.bind("<space>", toggle)
        tree.bind("<ButtonRelease-1>", lambda event: toggle() if tree.identify_element(event.x, event.y) != "Treeitem.indicator"
                  and tree.identify_row(event.y) else None)
        tree.bind("<Escape>", lambda _event: self.window.leave_profile_form() or "break")
        tree.bindtags((str(tree), tree.winfo_class(), "all"))
        return tree

    @staticmethod
    def _mark(tree, item: str) -> None:
        tree.item(item, text=("☑ " if item in tree.checked else "☐ ") + tree.names[item])

    def profile(self):
        """The profile as filled in; ValueError with a message for the user if a value is wrong."""
        from workbench_profiles import CHECKED, DOUBLES, profile_from_form

        return profile_from_form(self.name.get(), self.backends[self.backend.current()], self.platforms.checked,
                                 self.year_from.get(), self.year_to.get(), self.size.get(),
                                 self.genres.checked, [name for name, variable in self.metadata.items() if variable.get()],
                                 self.stars.get(), self.games_dir.get(), self.esde_dir.get(),
                                 (None, *DOUBLES)[self.doubles.current()],
                                 [name for name, variable in self.transfer.items() if variable.get()],
                                 (None, *CHECKED)[self.checked.current()], self.composed.get())

    def _choose_folder(self, variable) -> None:
        """The program's own folder choice for a target folder (an SD card's ROMs), in place of the form, as
        everywhere (Merkliste 112, before Windows' dialog). It starts at the typed folder or the nearest one of it
        that exists; Cancel and Esc bring the form back unchanged."""
        text = variable.get().strip().strip('"')
        start = Path(text) if text else None
        while start is not None and not start.is_dir():
            start = start.parent if start.parent != start else None
        form = self.frame

        def back() -> None:
            panel.frame.destroy()
            self.choosing = None
            form.pack(fill="both", expand=True)
            self.window._refresh_locks()

        def chosen(folder: Path) -> None:
            variable.set(str(folder))
            back()

        form.pack_forget()
        panel = self.choosing = FolderPanel(self.window, start, on_chosen=chosen, on_close=back)
        panel.frame.pack(fill="both", expand=True)
        panel.tree.focus_set()


class InfoPanel:
    """The gamelist report (g) in place of the list: blocks of workbench_view."""

    def __init__(self, window: "ReviewWindow", kind: str, title: str, subtitle: str, blocks: list):
        self.window = window
        self.kind = kind  # "report"
        self.blocks = blocks
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        heading = ttk.Frame(frame)
        heading.pack(fill="x", pady=(0, 8))
        accent = _KEEP_TEXT
        ttk.Label(heading, text=title, font=window.bold_font, foreground=accent).pack(side="left")
        if subtitle:
            ttk.Label(heading, text=subtitle, foreground=_LINE_COLOR).pack(side="left", padx=(16, 0))
        ttk.Label(heading, text=tr("report.close_hint"), foreground=_LIGHT_GRAY).pack(side="right")
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        text = self.text = tk.Text(body, wrap="word", background=_BLACK, foreground=_WHITE, borderwidth=0,
                                   highlightthickness=0, padx=8, pady=4, cursor="arrow",
                                   font=tkfont.nametofont("TkDefaultFont"))
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        # The heading's spacing above makes the gap; a blank line besides (with that spacing too) made it twice.
        text.tag_configure("heading", font=window.bold_font, foreground=accent, spacing1=18, spacing3=4)
        text.tag_configure("label", font=window.bold_font)
        text.tag_configure("note", foreground=_LINE_COLOR)
        text.tag_configure("value", lmargin1=0, lmargin2=24)
        for block in blocks:
            if block[0] == "heading":
                text.insert("end", block[1].upper() + "\n", "heading")
            elif block[0] == "field":
                text.insert("end", block[1] + ": ", ("label", "value"))
                text.insert("end", block[2] + "\n", "value")
            elif block[0] == "note":
                text.insert("end", block[1] + "\n", "note")
            else:
                text.insert("end", block[1] + "\n")
        text.configure(state="disabled")  # to read, not to type into; the window's keys stay active
        text.bindtags((str(text), "Text", str(window.root), "all"))
        window.bind_zoom(text)

    def plain_text(self) -> str:
        return self.text.get("1.0", "end").strip()


class GamePanel:
    """One game (Enter), of the list or of the golden copy (Merkliste 165): left the chosen medium and below it a
    tile for each, right what is known, what is missing and the files; below that the buttons."""

    _GAP = 10

    def __init__(self, window: "ReviewWindow", kind: str, view, folder: Path | None = None,
                 found: bool = False):
        self.window = window
        self.kind = kind  # "game", or "golden_game": in the golden copy's yellow
        self.folder = folder  # for o
        self.back = None  # golden_game: the golden copy's page of its platform, shown again when it closes
        self.game = None  # golden_game: the game
        self.view = view
        self.chosen: int | None = None
        self.photos: dict = {}  # (path, width, height) -> the picture, or None if it cannot be shown
        self._asked: set = set()
        self._round = 0  # another game or another size: pictures still being read for the last one are dropped
        self._job = None
        self._width = 0
        self.accent = _CHANGED_TEXT if kind == "golden_game" else _KEEP_TEXT
        font = self.font = tkfont.nametofont("TkDefaultFont")
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        head = ttk.Frame(frame)
        head.pack(fill="x", pady=(0, 8))
        self.place = ttk.Label(head, foreground=_LINE_COLOR)
        self.place.pack(side="left")
        ttk.Label(head, text=tr("game.view.hint"), foreground=_LINE_COLOR).pack(side="right")
        footer = _FlowRow(frame)  # what does not fit moves to a further line
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        footer.add(ttk.Button(footer, text=tr("profile.edit"), command=window._edit_key))
        if found:  # opened from the search: x, k and t are in the list (Merkliste 253)
            footer.add(ttk.Button(footer, text=tr("game.view.in_list"), command=window.show_in_list))
        self.search_button = ttk.Button(footer, text=tr("scrape.search.button"), command=window.search_game)
        footer.add(self.search_button)
        footer.add(ttk.Button(footer, text=tr("game.view.folder"), command=window._open_golden_folder))
        self.export_button = None
        if kind == "golden_game":  # Merkliste 168
            self.export_button = ttk.Button(footer, command=lambda: self.exclude(not self.game.locked))
            footer.add(self.export_button)
            self.version_button = ttk.Button(footer, text=_with_key(tr("version.button"), "t"),
                                             command=window.other_version)
            footer.add(self.version_button)
        self.previous_button = ttk.Button(footer, text=tr("game.view.previous"), command=lambda: window.page_game(-1))
        footer.add(self.previous_button)
        self.next_button = ttk.Button(footer, text=tr("game.view.next"), command=lambda: window.page_game(1))
        footer.add(self.next_button)
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=2, uniform="game")
        body.columnconfigure(1, weight=3, uniform="game")
        canvas = self.canvas = tk.Canvas(body, background=_BLACK, borderwidth=0, highlightthickness=0, width=10,
                                         height=10)
        canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        text = self.text = tk.Text(body, wrap="word", background=_BLACK, foreground=_WHITE, borderwidth=0, width=10,
                                   height=10, highlightthickness=0, padx=8, pady=0, cursor="arrow", font=font)
        text.grid(row=0, column=1, sticky="nsew")
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        scrollbar.grid(row=0, column=2, sticky="ns")
        text.configure(yscrollcommand=scrollbar.set)
        self.title_font = tkfont.Font(**font.actual())
        text.tag_configure("title", font=self.title_font, foreground=self.accent, spacing3=2)
        text.tag_configure("stars", foreground=_CHANGED_TEXT, spacing1=6)
        text.tag_configure("first", spacing1=12)
        text.tag_configure("heading", font=window.bold_font, foreground=self.accent, spacing1=18, spacing3=4)
        text.tag_configure("label", font=window.bold_font)
        text.tag_configure("note", foreground=_LINE_COLOR)
        text.tag_configure("keep", foreground=_KEEP_TEXT)
        text.tag_configure("marked", foreground=_MARKED_TEXT)
        text.tag_configure("value", lmargin1=0, lmargin2=24)
        text.bindtags((str(text), "Text", str(window.root), "all"))
        for widget in (text, canvas):
            window.bind_zoom(widget)
            for key, action in (("Left", lambda: self.step(-1)), ("Right", lambda: self.step(1)),
                                ("Prior", lambda: window.page_game(-1)), ("Next", lambda: window.page_game(1)),
                                ("Up", lambda: text.yview_scroll(-2, "units")),
                                ("Down", lambda: text.yview_scroll(2, "units")),
                                ("Home", lambda: text.yview_moveto(0)), ("End", lambda: text.yview_moveto(1))):
                widget.bind(f"<{key}>", lambda _event, action=action: action() or "break")
        canvas.bind("<Button-1>", self._clicked)
        canvas.bind("<Double-Button-1>", lambda event: self._clicked(event) and self.open_medium() or "break")
        canvas.bind("<Configure>", lambda _event: self._later())
        text.bind("<Configure>", lambda _event: self._later())
        frame.bind("<Destroy>", lambda event: self._gone() if event.widget is frame else None)
        self.show(view)

    def show(self, view, place: str = "") -> None:
        """Another game, or the same one with more known about it. The medium stays the same kind, so that all
        screenshots can be looked through."""
        from workbench_gameview import Tile

        before = self.view.tiles[self.chosen] if self.chosen is not None else Tile("", "")
        same = view.title == self.view.title and view.file == self.view.file
        self.view = view
        self.chosen = next((index for index, tile in enumerate(view.tiles)
                            if tile.category == before.category and tile.path is not None), None)
        if self.chosen is None:
            self.chosen = view.first_tile()
        if self.export_button is not None and self.game is not None:
            self.export_button.configure(text=tr("game.view.allow" if self.game.locked else "game.view.exclude"))
        self.place.configure(text=place or self.place.cget("text"))
        self._round += 1
        self._asked.clear()
        if not same:
            self.photos.clear()
        self._write(top=not same)
        self._draw()

    def exclude(self, exclude: bool) -> None:
        """The button, x and k: no export takes this game of the golden copy, or all may again (Merkliste 168)."""
        from workbench_golden import exclude_game

        if self.back is None or self.game is None:
            return
        changed, text = exclude_game(self.window.collection_root, self.game, exclude)
        if changed:
            self.back.changed = True
            self.back.show()
            self.show(self.window._golden_view(self.back, self.game))
        self.window.status.set(text)

    def _gone(self) -> None:
        self._round += 1
        if self._job is not None:
            self.window.root.after_cancel(self._job)
            self._job = None

    def _later(self) -> None:
        """The window changes its size: drawn anew once it rests."""
        if self._job is not None:
            self.window.root.after_cancel(self._job)
        self._job = self.window.root.after(60, self._fit)

    def _fit(self) -> None:
        self._job = None
        if self.text.winfo_width() != self._width:
            self._write(top=False)
        self._round += 1
        self._asked.clear()
        self._draw()

    # The text ---------------------------------------------------------------------------------

    def _write(self, top: bool) -> None:
        text, view, font = self.text, self.view, self.font
        self.title_font.configure(family=font.actual("family"), size=round(abs(font.actual("size")) * 1.5),
                                  weight="bold")
        self._width = text.winfo_width()
        at = text.yview()[0]
        text.configure(state="normal")
        text.delete("1.0", "end")

        def mark(column: str) -> str:
            return f"  {view.marks[column]}" if column in view.marks else ""

        text.insert("end", view.title + mark("name") + "\n", "title")
        text.insert("end", f"{view.file}   {view.size}".rstrip() + "\n", "note")
        if view.rating is not None:
            from workbench_view import stars

            shown = stars(view.rating)  # half steps, as in the list
            text.insert("end", shown + "☆" * (5 - len(shown)), "stars")
            text.insert("end", f"  {view.rating * 5:g} / 5{mark('rating')}\n")
        blocks = view.blocks[1:]  # without its first heading: the title stands there
        drawn = {tr("game.field.name"), tr("game.field.rating")}
        facts = []
        while blocks and blocks[0][0] in ("field", "note"):
            block = blocks.pop(0)
            if block == ("note", tr("game.edit_hint")):
                continue  # there is a button for it
            if block[0] == "note":
                text.insert("end", block[1] + "\n", ("note", "first"))
            elif block[1] not in drawn:
                facts.append(block)
        self._write_facts(facts)
        for block in blocks:
            if block[0] == "heading":
                text.insert("end", block[1].upper() + "\n", "heading")
            elif block[0] == "field":
                text.insert("end", block[1] + ": ", ("label", "value"))
                if block[3:] == ("verified",):
                    text.image_create("end", image=self.window.check_mark(), align="center")
                text.insert("end", block[2] + "\n", "value")
            else:
                style = {"+": "keep", "-": "marked"}.get(block[1][:1]) if block[0] == "line" else block[0]
                text.insert("end", block[1] + "\n", style or ())
        text.configure(state="disabled")
        text.yview_moveto(0 if top else at)

    def _write_facts(self, facts: list) -> None:
        """Two columns of label and value; a value too long for its column gets a line of its own."""
        text, font, bold = self.text, self.font, self.window.bold_font
        if not facts:
            return
        half = max((self._width - 24) // 2, 200)
        label = max(bold.measure(name + ":") for _field, name, _value in facts) + 16
        text.configure(tabs=(label, half, half + label))
        text.tag_configure("fact", lmargin2=label)
        column, tags = 0, ("fact", "first")
        for _field, name, value in facts:
            long = label + font.measure(value) + 16 > half
            if column and long:
                text.insert("end", "\n")
                column, tags = 0, ("fact",)
            text.insert("end", ("\t" if column else "") + name + ":", ("label", *tags))
            text.insert("end", "\t" + value, tags)
            column = 0 if long else 1 - column
            if not column:
                text.insert("end", "\n")
                tags = ("fact",)
        if column:
            text.insert("end", "\n")

    def plain_text(self) -> str:
        return self.text.get("1.0", "end").strip().replace(":\t", ": ").replace("\t", "\n")

    # The media --------------------------------------------------------------------------------

    def _draw(self) -> None:
        """The chosen medium large, below it the tiles, four in a row."""
        canvas, tiles, gap = self.canvas, self.view.tiles, self._GAP
        canvas.delete("all")
        width, height = canvas.winfo_width() - 2, canvas.winfo_height() - 2
        if width < 80 or height < 80:
            return  # not shown yet
        line = self.font.metrics("linespace")
        small = self._small_font = tkfont.Font(**self.font.actual())  # kept: Tk forgets a font nobody holds
        small.configure(size=round(self.font.actual("size") * 0.8))
        columns = 4 if len(tiles) <= 12 else 6
        rows = -(-len(tiles) // columns)
        wide = (width - (columns - 1) * gap) // columns
        high = max(24, min(round(wide * 0.7), (height // 2) // rows - line - gap))
        top = height - rows * (high + line + gap)
        wishes = []
        self._boxes = []  # (left, top, right, bottom, index of the tile or None: the large one)
        chosen = tiles[self.chosen] if self.chosen is not None else None
        self._boxes.append((0, 0, width, top - gap, None))
        canvas.create_rectangle(0, 0, width, top - gap, outline=_GRAY, fill="#111111")
        self._fill(chosen, 0, 0, width, top - gap, True, wishes)
        for index, tile in enumerate(tiles):
            left, upper = (index % columns) * (wide + gap), top + (index // columns) * (high + line + gap)
            self._boxes.append((left, upper, left + wide, upper + high + line, index))
            there = tile.path is not None
            canvas.create_rectangle(left, upper, left + wide, upper + high, fill="#111111" if there else _BLACK,
                                    outline=self.accent if index == self.chosen else _GRAY,
                                    width=2 if index == self.chosen else 1, dash=() if there else (4, 3))
            if there:
                self._fill(tile, left, upper, left + wide, upper + high, False, wishes)
            elif tile.lacking:
                self._say(tr("game.medium.lacking"), left, upper, left + wide, upper + high, _LINE_COLOR)
            label, font = tile.label, self.font
            if font.measure(label) > wide:  # a little smaller first, cut only if that does not fit either
                font = small
            while len(label) > 1 and font.measure(label) > wide:
                label = label[:-1]
            canvas.create_text(left + wide // 2, upper + high + 2, text=label, anchor="n", font=font,
                               fill=_WHITE if there else _LIGHT_GRAY)
        wishes = [wish for wish in wishes if wish not in self._asked]
        if wishes:
            self._asked.update(wishes)
            self._load(wishes, self._round)

    def _say(self, text: str, left, top, right, bottom, color, font=None) -> None:
        self.canvas.create_text((left + right) // 2, (top + bottom) // 2, text=text, fill=color, justify="center",
                                font=font or self.font, width=max(right - left - 8, 1))

    def _fill(self, tile, left, top, right, bottom, large: bool, wishes: list) -> None:
        """A picture, or what stands for a medium that is none."""
        if tile is None:
            self._say(tr("game.medium.no_picture"), left, top, right, bottom, _LINE_COLOR)
            return
        if tile.is_picture:
            key = (tile.path, right - left - 8, bottom - top - 8)
            if key not in self.photos:
                wishes.append(key)
                return
            if self.photos[key] is not None:
                self.canvas.create_image((left + right) // 2, (top + bottom) // 2, image=self.photos[key])
                return
            sign, words = "?", f"{tile.path.name}\n{tr('game.medium.not_shown')}"
        else:
            sign = "▶" if tile.category == "video" else tile.path.suffix.removeprefix(".").upper() or "?"
            words = f"{tile.path.name}\n{tr('game.medium.opens')}"
        if not large:
            self._say(sign, left, top, right, bottom, _WHITE, self.title_font)
            return
        line = self.font.metrics("linespace")
        self._say(sign, left, top, right, bottom - 4 * line, self.accent, self.title_font)
        self._say(words, left, top + 2 * line, right, bottom, _WHITE)

    def _load(self, wishes: list, number: int) -> None:
        """Reads the pictures in the background, the large one first: on a NAS that takes its time."""
        from workbench_gameview import load_picture

        def work(hand_over) -> None:
            for key in wishes:
                if number != self._round:
                    return
                hand_over((key, load_picture(*key)))

        self.window._aside(work, lambda answer: self._loaded(number, *answer))

    def _loaded(self, number: int, key, data: bytes | None) -> None:
        if number != self._round:
            return
        photo = None
        if data is not None:
            try:
                photo = tk.PhotoImage(master=self.window.root, data=data)
                factor = max(-(-photo.width() // key[1]), -(-photo.height() // key[2]), 1)
                if factor > 1:  # only without Pillow
                    photo = photo.subsample(factor)
            except tk.TclError:
                photo = None
        self.photos[key] = photo
        self._draw()

    def _clicked(self, event) -> bool:
        """A click chooses a tile; True if there is a medium at that place."""
        self.text.focus_set()
        for left, top, right, bottom, index in getattr(self, "_boxes", ()):
            if left <= event.x <= right and top <= event.y <= bottom:
                if index is None:
                    return self.chosen is not None
                if self.view.tiles[index].path is None:
                    return False
                self.choose(index)
                return True
        return False

    def choose(self, index: int) -> None:
        if index != self.chosen:
            self.chosen = index
            self._draw()

    def step(self, step: int) -> None:
        """← and →: the neighbouring medium that is there."""
        there = [index for index, tile in enumerate(self.view.tiles) if tile.path is not None]
        if there:
            at = there.index(self.chosen) if self.chosen in there else 0
            self.choose(there[max(0, min(len(there) - 1, at + step))])

    def open_medium(self) -> None:
        from workbench_gameview import open_medium

        if self.chosen is None:
            self.window.status.set(tr("game.medium.no_picture"))
            return
        tile = self.view.tiles[self.chosen]
        self.window.status.set(open_medium(tile) or tr("golden.view.opened", folder=tile.path.name))


class EditPanel:
    """The form for a game's information (e in the game view), in place of the list."""

    def __init__(self, window: "ReviewWindow", result, entry, info: dict | None, name: str | None = None):
        from workbench_view import EDIT_FIELDS, edit_label, form_values

        self.window = window
        self.result, self.entry = result, entry
        self.golden = None  # a game of the golden copy (Merkliste 32): (game, the panel it was opened from)
        values = form_values(info)
        self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)
        heading = ttk.Frame(self.frame)  # stays; the fields below it scroll (Merkliste 118)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.area = _ScrollArea(self.frame)
        self.area.grid(row=1, column=0, sticky="nsew")
        frame = self.area.inner
        frame.columnconfigure(1, weight=1)
        ttk.Label(heading, text=tr("game.edit.title", name=name or entry.path.name), font=window.bold_font,
                  foreground=_CHANGED_TEXT if name else _KEEP_TEXT).pack(side="left")
        ttk.Button(heading, text=tr("settings.cancel"), command=window.close_edit).pack(side="right", padx=(8, 0))
        ttk.Button(heading, text=tr("settings.save"), command=window.save_edit).pack(side="right")
        ttk.Label(heading, text=tr("game.edit.hint"), foreground=_LIGHT_GRAY).pack(side="right", padx=(0, 16))
        self.fields = {}
        widgets = []
        for row, (column, kind) in enumerate(EDIT_FIELDS, start=1):
            if kind == "flag":
                variable = tk.BooleanVar(frame, values[column])
                widget = ttk.Checkbutton(frame, text=edit_label(column), variable=variable, style=_DOT_STYLE)
                widget.grid(row=row, column=1, sticky="w", pady=2)
                self.fields[column] = variable
            elif kind == "genre":  # Recalbox's genres; the number is stored
                from workbench_genres import choices

                ttk.Label(frame, text=edit_label(column)).grid(row=row, column=0, sticky="nw", padx=(0, 16), pady=3)
                options = [(None, tr("game.edit.no_genre"))] + choices()
                self.genre_numbers = [number for number, _label in options]
                current = values[column] if values[column] in self.genre_numbers else None
                variable = tk.StringVar(frame, options[self.genre_numbers.index(current)][1])
                widget = ttk.Combobox(frame, textvariable=variable, values=[label for _number, label in options],
                                      state="readonly", height=20,
                                      width=max(len(label) for _number, label in options) + 2)
                widget.grid(row=row, column=1, sticky="w", pady=3)
                self.genre_labels = [label for _number, label in options]
                self.fields[column] = variable
            else:
                ttk.Label(frame, text=edit_label(column)).grid(row=row, column=0, sticky="nw", padx=(0, 16), pady=3)
                if kind == "multiline":
                    widget = tk.Text(frame, height=5, wrap="word", background=_DARK_GRAY, foreground=_WHITE,
                                     insertbackground=_WHITE, borderwidth=0, highlightthickness=1,
                                     highlightbackground=_GRAY, highlightcolor=_LINE_COLOR,
                                     font=tkfont.nametofont("TkDefaultFont"))
                    widget.insert("1.0", values[column])
                    self.fields[column] = widget
                else:
                    variable = tk.StringVar(frame, values[column])
                    widget = ttk.Entry(frame, textvariable=variable)
                    self.fields[column] = variable
                widget.grid(row=row, column=1, sticky="ew", pady=3)
            widgets.append(widget)
        # Typed letters stay text: the window's keys must not fire in the form.
        for widget in widgets:
            widget.bindtags((str(widget), widget.winfo_class(), "all"))
            widget.bind("<Escape>", lambda _event: window.close_edit() or "break")
            widget.bind("<Control-s>", lambda _event: window.save_edit() or "break")
            widget.bind("<Control-S>", lambda _event: window.save_edit() or "break")
            window.bind_zoom(widget)
        self.area.watch()
        self.first = widgets[0]

    def values(self) -> dict:
        result = {}
        for column, field in self.fields.items():
            if isinstance(field, tk.Text):
                result[column] = field.get("1.0", "end")
            elif column == "genreid":
                label = field.get()
                result[column] = self.genre_numbers[self.genre_labels.index(label)] if label in self.genre_labels else None
            else:
                result[column] = field.get()
        return result


class _FlowRow(ttk.Frame):
    """Widgets side by side, right-aligned. What does not fit moves to a further line, so in a narrow
    window or with a large font no button is cut off."""

    _GAP = 8

    def __init__(self, master) -> None:
        super().__init__(master, width=1, height=1)
        self.items: list = []
        self.hidden: set = set()
        self._pending = False
        self.bind("<Configure>", lambda event: self._layout())

    def add(self, widget) -> None:
        self.items.append(widget)
        widget.bind("<Configure>", lambda event: self._later(), add="+")  # a new font size, say
        self._later()

    def show(self, widget, visible: bool) -> None:
        (self.hidden.discard if visible else self.hidden.add)(widget)
        if not visible:
            widget.place_forget()
        self._layout()

    def _later(self) -> None:
        if not self._pending:
            self._pending = True
            self.after_idle(self._layout)

    def lines(self, width: int) -> list[list]:
        """The shown widgets in lines that fit into width; each line keeps the order."""
        result: list[list] = [[]]
        used = 0
        for widget in (item for item in self.items if item not in self.hidden):
            need = widget.winfo_reqwidth() + (self._GAP if result[-1] else 0)
            if result[-1] and used + need > width:
                result.append([])
                need, used = widget.winfo_reqwidth(), 0
            result[-1].append(widget)
            used += need
        return result

    def _height(self, widget) -> int:
        """Of the buttons of a group only: its heading stands above the line of the other widgets."""
        group = getattr(widget, "row", None)
        return (group if group is not None else widget).winfo_reqheight()

    def _layout(self) -> None:
        self._pending = False
        width = self.winfo_width()
        if width <= 1:  # not drawn yet: one line, laid out again once the frame has its width
            width = sum(item.winfo_reqwidth() + self._GAP for item in self.items)
        for item in self.items:
            if isinstance(item, _ButtonGroup):
                item.fit(width)
        y = 0
        for line in self.lines(width):
            height = max((widget.winfo_reqheight() for widget in line), default=0)
            middle = height - max((self._height(widget) for widget in line), default=0) // 2
            x = width
            for widget in reversed(line):
                x -= widget.winfo_reqwidth()
                below = self._height(widget) - self._height(widget) // 2
                widget.place(x=x, y=y + min(height, middle + below) - widget.winfo_reqheight())
                x -= self._GAP
            y += height + (self._GAP // 2)
        y = max(1, y - self._GAP // 2)
        if int(self.cget("height")) != y:
            self.configure(height=y)


class _ButtonGroup(ttk.Frame):
    """Buttons that belong together under one heading with a line, like the table's headings (Merkliste 184, 186)."""

    def __init__(self, master, title: str) -> None:
        super().__init__(master)
        self.heading = ttk.Label(self, text=title, font="TkHeadingFont", foreground=_WHITE, anchor="center")
        self.heading.pack(fill="x")
        tk.Frame(self, height=1, background=_LINE_COLOR).pack(fill="x", pady=(1, 3))
        self.row = ttk.Frame(self)
        self.row.pack(anchor="e")
        self.buttons: list = []
        self._lines: list = []

    def add(self, text: str, command) -> ttk.Button:
        button = ttk.Button(self.row, text=text, command=command)
        self.buttons.append(button)
        self.fit(None)
        return button

    def fit(self, width: int | None) -> None:
        """Puts the buttons side by side, in a window too narrow for that into further lines."""
        lines, used = [[]], 0
        for button in self.buttons:
            need = button.winfo_reqwidth() + (_FlowRow._GAP if lines[-1] else 0)
            if width is not None and lines[-1] and used + need > width:
                lines.append([])
                need, used = button.winfo_reqwidth(), 0
            lines[-1].append(button)
            used += need
        if lines == self._lines:
            return
        self._lines = lines
        for line, buttons in enumerate(lines):
            for column, button in enumerate(buttons):
                button.grid(row=line, column=column, sticky="ew", padx=(_FlowRow._GAP if column else 0, 0),
                            pady=(_FlowRow._GAP // 2 if line else 0, 0))
        self.update_idletasks()  # the new size, for the line the group stands in


class _WayBar(tk.Frame):
    """The way on top of every page: Collection, Golden Copy, Devices; each with its most important number and what is
    open there. The current one is filled with its color, a click on another one leads there."""

    def __init__(self, window: "ReviewWindow"):
        super().__init__(window.root, background="#111111", padx=8, pady=6)
        self.window = window
        self.active = None
        self.enabled = True
        self.stations: dict = {}
        for index, station in enumerate(workbench_way.STATIONS):
            if index:
                tk.Label(self, text="▶", background="#111111", foreground=_LIGHT_GRAY).grid(row=0, column=2 * index - 1,
                                                                                           padx=6)
            self.columnconfigure(2 * index, weight=1, uniform="station")
            box = tk.Frame(self, highlightthickness=1, highlightbackground=_GRAY)
            box.grid(row=0, column=2 * index, sticky="nsew")
            strip = tk.Frame(box, width=4, background=_STATION_COLORS[station])
            strip.pack(side="left", fill="y")
            title = tk.Label(box, text=workbench_way.title(station), font=window.bold_font, anchor="w", padx=8)
            title.pack(fill="x", pady=(3, 0))
            detail = tk.Label(box, font="TkDefaultFont", anchor="w", padx=8)
            detail.pack(fill="x", pady=(0, 3))
            self.stations[station] = (box, title, detail)
            for widget in (box, strip, title, detail):
                widget.bind("<Button-1>", lambda _event, station=station: window.go_station(station))
        self.show(None)

    def show(self, active: str | None, details: dict | None = None, enabled: bool = True) -> None:
        self.active, self.enabled = active, enabled
        for station, (box, title, detail) in self.stations.items():
            chosen = station == active
            color = _STATION_COLORS[station] if chosen else _BLACK
            box.configure(background=color, highlightbackground=color if chosen else _GRAY,
                          cursor="" if chosen or not enabled else "hand2")
            title.configure(background=color,
                            foreground="#000000" if chosen else _WHITE if enabled else _LINE_COLOR)
            detail.configure(background=color, foreground="#000000" if chosen else "#bbbbbb" if enabled else _LIGHT_GRAY)
            if details is not None:
                detail.configure(text=details[station])


def _with_key(text: str, key: str) -> str:
    """A button's text with the key that does the same."""
    return f"{text}  {key}"


def _dark_menu(master) -> tk.Menu:
    return tk.Menu(master, tearoff=False, background=_DARK_GRAY, foreground=_WHITE, activebackground=_SELECTED,
                   activeforeground=_WHITE, disabledforeground=_LIGHT_GRAY, selectcolor=_WHITE,
                   font=tkfont.nametofont("TkDefaultFont"))


class _FilterBar(ttk.Frame):
    """The filters below the search: a button for each, with a menu; one that is set is yellow and names its value. In a
    narrow window a single button holds them all. On the right "Names only" (a platform's list) and Reset."""

    _GAP = 8

    def __init__(self, window: "ReviewWindow"):
        super().__init__(window.root, padding=(8, 8, 8, 0))
        self.window = window
        self.place_shown = "list"
        self.filters = workbench_filter.Filters()
        self._menu = None
        self._chosen_text = ""
        self.buttons = {kind: ttk.Button(self, command=lambda kind=kind: self.open(kind)) for kind in workbench_filter.KINDS}
        self.all_button = ttk.Button(self, command=self.open_all, style="Filter.TButton")  # measured before it shows
        self.reset_button = ttk.Button(self, text=tr("filter.reset"), command=window.clear_filters)
        self.compact = ttk.Checkbutton(self, text=tr("window.compact"), variable=window.compact,
                                       command=window._compact_changed)
        self.view_switch = ttk.Frame(self)  # the games of the golden copy as pictures or as a list
        self.view_buttons = {view: ttk.Button(self.view_switch, text=tr(f"golden.view.{view}"),
                                              command=lambda view=view: window.show_games_view(view))
                             for view in (PICTURES, "list")}
        for button in self.view_buttons.values():
            button.pack(side="left", padx=(0 if button is self.view_buttons[PICTURES] else 4, 0))
        self.bind("<Configure>", lambda _event: self.fit())

    def show(self, place: str, filters: workbench_filter.Filters) -> None:
        self.place_shown, self.filters = place, filters
        for kind, button in self.buttons.items():
            value = getattr(filters, kind)
            text = workbench_filter.button_text(kind, value)
            if kind == workbench_filter.PLATFORM and place in ("list", "games") and self.window._platform_name(place):
                text = f'{tr("filter.platform")}: {self.window._platform_name(place)}'
            button.configure(text=text + " ▾", style="Filter.TButton" if value is None else "Set.Filter.TButton")
        self._chosen_text = workbench_filter.chosen_text(filters)
        self.all_button.configure(style="Set.Filter.TButton" if self._chosen_text else "Filter.TButton")
        if place in ("games", "device"):
            for view, button in self.view_buttons.items():
                button.configure(style="Filter.TButton" if view != self.window.info_panel.view else
                                 "Devices.Filter.TButton" if place == "device" else "Set.Filter.TButton")
        self.fit()

    def _right(self) -> list:
        own = {"list": [self.compact], "games": [self.view_switch], "device": [self.view_switch]}.get(self.place_shown, [])
        return own + ([self.reset_button] if self.filters else [])

    def _kinds(self) -> list[str]:
        """Without a platform to go to (a folder opened on its own) that button has nothing to offer."""
        return [kind for kind in workbench_filter.KINDS if kind != workbench_filter.PLATFORM
                or self.place_shown not in ("list", "games")
                or self.window.other_platforms()]

    def fit(self) -> None:
        width = self.winfo_width() - 16
        right, left = self._right(), [self.buttons[kind] for kind in self._kinds()]
        needed = sum(widget.winfo_reqwidth() + self._GAP for widget in (*left, *right))
        if 1 < width < needed:
            left = [self.all_button]
            beside = sum(widget.winfo_reqwidth() + self._GAP for widget in right)
            self.all_button.configure(text=(self._chosen_text or tr("filter.title")) + " ▾")
            if self.all_button.winfo_reqwidth() + beside > width:  # too much is chosen: yellow says so
                self.all_button.configure(text=tr("filter.title") + " ▾")
        wanted = ([str(widget) for widget in left], [str(widget) for widget in right])
        if wanted == getattr(self, "_shown", None):
            return
        self._shown = wanted
        for child in self.winfo_children():
            if child is not self._menu:
                child.pack_forget()
        for widget in reversed(right):
            widget.pack(side="right", padx=(self._GAP, 0))
        for widget in left:
            widget.pack(side="left", padx=(0, self._GAP))

    def smallest(self) -> int:
        """The width that always suffices, whatever is chosen."""
        shown = self.all_button.cget("text")
        self.all_button.configure(text=tr("filter.title") + " ▾")
        needed = sum(widget.winfo_reqwidth() for widget in (self.all_button, self.reset_button)) + \
            max(self.compact.winfo_reqwidth(), self.view_switch.winfo_reqwidth())
        self.all_button.configure(text=shown)
        return needed + 4 * self._GAP

    def _fill(self, menu: tk.Menu, kind: str) -> None:
        window = self.window
        if kind == workbench_filter.PLATFORM and self.place_shown in ("list", "games"):
            for label, rows in window.other_platforms():
                below = _dark_menu(menu)
                for row in rows:
                    from workbench_db import platform_heading

                    golden = self.place_shown == "games"
                    below.add_command(label=row.name if golden else platform_heading(row),
                                      command=lambda folder=row.name if golden else row.folder: window.jump_to(folder))
                menu.add_cascade(label=label, menu=below)
            return
        chosen = getattr(self.filters, kind)
        marked = self._chosen[kind] = tk.StringVar(self, repr(chosen))
        groups = workbench_filter.menu_groups(kind, self.place_shown, window.filter_choices(kind))
        for number, (heading, items) in enumerate(groups):
            if number:
                menu.add_separator()
            if heading:
                menu.add_command(label=heading, state="disabled", font=window.bold_font)
            for value, text, key in items:
                menu.add_radiobutton(label=text, variable=marked, value=repr(value), accelerator=key,
                                     command=lambda value=value: window.set_filter(kind, value))

    def menu(self, kind: str | None = None) -> tk.Menu:
        """One filter's choices, or all filters with theirs below them."""
        if self._menu is not None:
            self._menu.destroy()
        menu = self._menu = _dark_menu(self)
        self._chosen = {}  # kept: Tk forgets a variable nobody holds
        if kind is not None:
            self._fill(menu, kind)
            return menu
        for each in self._kinds():
            below = _dark_menu(menu)
            self._fill(below, each)
            menu.add_cascade(label=self.buttons[each].cget("text").removesuffix(" ▾"), menu=below)
        if self.filters:
            menu.add_separator()
            menu.add_command(label=tr("filter.reset"), accelerator=tr("keys.esc"), command=self.window.clear_filters)
        return menu

    def _post(self, menu: tk.Menu, button) -> None:
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            menu.grab_release()

    def open(self, kind: str) -> None:
        self._post(self.menu(kind), self.buttons[kind])

    def open_all(self) -> None:
        first = self.all_button if self.all_button.winfo_manager() else self.buttons[self._kinds()[0]]
        self._post(self.menu(), first)


class _MoreButton(ttk.Button):
    """More: what is needed less often, in a menu below the button. entries() gives (text, key, command, enabled
    [, tooltip]), None for a line between."""

    def __init__(self, master, entries):
        super().__init__(master, text=tr("way.more") + " ▾", command=self.open)
        self.entries = entries

    def menu(self) -> tk.Menu:
        if getattr(self, "_menu", None) is not None:
            self._menu.destroy()
        menu = self._menu = tk.Menu(
            self, tearoff=False, background=_DARK_GRAY, foreground=_WHITE, activebackground=_SELECTED,
            activeforeground=_WHITE, disabledforeground=_LIGHT_GRAY, font=tkfont.nametofont("TkDefaultFont"))
        self.tips = {}  # place in the menu -> tooltip
        for index, entry in enumerate(self.entries()):
            if entry is None:
                menu.add_separator()
            else:
                text, key, command, enabled, *tip = entry
                if tip:
                    self.tips[index] = tip[0]
                if isinstance(command, list):  # a menu of its own
                    below = _dark_menu(menu)
                    for name, short, action, possible in command:
                        below.add_command(label=name, accelerator=short, command=action,
                                          state="normal" if possible else "disabled")
                    menu.add_cascade(label=text, menu=below, state="normal" if enabled else "disabled")
                    continue
                menu.add_command(label=text, accelerator=key, command=command, state="normal" if enabled else "disabled")
        return menu

    def open(self) -> None:
        from workbench_tooltip import MenuTooltip

        menu = self.menu()
        tooltip = MenuTooltip(menu, self.tips, (_GRAY, _WHITE), tkfont.nametofont("TkDefaultFont")) \
            if self.tips else None
        if tooltip is not None:
            tooltip.start()
        try:
            menu.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height())
        finally:
            menu.grab_release()
            if tooltip is not None and sys.platform == "win32":  # there the call ends with the menu
                tooltip.stop()


class OverviewPanel:
    """The collection: one row per platform folder, in place of the file list. The start page."""

    _NUMERIC = ("files", "games", "marked", "removed", "complete", "verified")
    _COLUMNS = (*_NUMERIC, "last_scan", "state", "golden")
    # A line above the headings names what two columns share.
    _GROUPS = (("overview.delete", ("marked", "removed")), ("overview.metadata", ("complete",)),
               ("overview.nointro", ("verified",)))

    def __init__(self, window: "ReviewWindow", rows):
        from workbench_db import column_text

        self.window = window
        self.rows = {row.folder: row for row in rows}
        frame = self.frame = ttk.Frame(window.middle, padding=(16, 8, 16, 8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)
        heading = ttk.Frame(frame)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        heading.columnconfigure(1, weight=1)
        title = ttk.Frame(heading)
        title.grid(row=0, column=0, sticky="w")
        ttk.Label(title, text=tr("overview.title"), font=window.bold_font, foreground=_WHITE).pack(side="left")
        self.version_label = ttk.Label(title, text=program_version(), foreground=_LINE_COLOR)
        self.version_label.pack(side="left", padx=(16, 16))
        heading.bind("<Configure>", lambda event: self._fit_version(event.width))
        # On screen: (Cancel while scanning) Hide empty, Open, Scan, More, the next step; what does not fit moves to
        # a further line.
        self.controls = _FlowRow(heading)
        self.controls.grid(row=0, column=1, sticky="ew")
        self.cancel_button = ttk.Button(self.controls, text=tr("settings.cancel"), command=window.cancel_scan_all)
        self.controls.add(self.cancel_button)
        self.controls.show(self.cancel_button, False)
        self.hide_empty = tk.BooleanVar(frame, load_hide_empty(window.settings_path))
        self.hide_box = ttk.Checkbutton(self.controls, text=tr("overview.hide_empty"), variable=self.hide_empty,
                                        command=self._hide_empty_changed, style=_DOT_STYLE)
        self.controls.add(self.hide_box)
        self.open_button = ttk.Button(self.controls, text=tr("overview.open"), command=self.open)
        self.scan_button = ttk.Button(self.controls, text=tr("overview.scan") + " ▾",  # it opens a menu
                                      command=self.show_scan_menu)
        self.more_button = _MoreButton(self.controls, self.more_entries)
        self.next_button = ttk.Button(self.controls)
        self.buttons = [self.open_button, self.scan_button, self.more_button, self.next_button]
        for button in self.buttons:
            self.controls.add(button)
        self._show_next_step()

        self.sort_column, self.sort_descending = load_overview_sort(window.settings_path)
        self.games = workbench_search.CollectionSearch(window.collection_root)
        self.found = workbench_search.Found()  # the games the search shows below their platforms (P4)
        self._shown_games: dict = {}  # the rows of these games -> game
        self._kept: set = set()  # folders n just hid: they stay in sight while the page is open (Merkliste 230)
        self.tree = ttk.Treeview(frame, columns=self._COLUMNS, selectmode="extended", style=_OVERVIEW_STYLE)
        self.tree.heading("#0", text=tr("overview.platform"), anchor="w", command=lambda: self.sort_by("platform"))
        self.tree.column("#0", width=200, stretch=True)
        for column in self._COLUMNS:
            numeric = column in self._NUMERIC
            self.tree.heading(column, text=column_text(column), anchor="e" if numeric else "w")
            if numeric:  # a click on the heading sorts by this column, a second click the other way round
                self.tree.heading(column, command=lambda column=column: self.sort_by(column))
            self.tree.column(column, width=110 if numeric else 200, anchor="e" if numeric else "w",
                             stretch=not numeric)
        self.tree.grid(row=2, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=2, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.groups = tk.Canvas(frame, height=1, highlightthickness=0, borderwidth=0, background=_DARK_GRAY)
        self.groups.grid(row=1, column=0, sticky="ew")
        self.widths = {}
        self.tree.bind("<Configure>", lambda _event: self.widths and self._choose_columns(), add="+")
        for event in ("<Configure>", "<B1-Motion>", "<ButtonRelease-1>"):  # a column dragged wider, say
            self.tree.bind(event, lambda _event: self._draw_groups(), add="+")

        self._fit_columns(rows)
        self.tree.tag_configure("total", font=window.bold_font)
        self.tree.tag_configure("maker", font=window.bold_font, foreground=_KEEP_TEXT)
        self.tree.tag_configure("separator", foreground=_LINE_COLOR)
        self.tree.tag_configure("changed", foreground=_CHANGED_TEXT)
        italic = self.window.italic_font
        self.tree.tag_configure("left_out", foreground=_CHANGED_TEXT, font=italic)
        self.tree.tag_configure("unassignable", foreground="#8a8a8a", font=italic)  # Merkliste 91: grey
        self.tree.tag_configure("discarded", foreground=_MARKED_TEXT)  # as in the list of a platform
        self.tree.tag_configure("more", foreground=_LINE_COLOR, font=italic)
        self._show_sort_arrow()
        self._fill()
        self.tree.bind("<Double-Button-1>", self._open_clicked)
        self.tree.bind("<Return>", lambda _event: self.open() or "break")
        self._anchor = None  # where a choice with Shift and an arrow began (Merkliste 272)
        self.tree.bind("<Shift-Up>", lambda _event: self._extend(-1))
        self.tree.bind("<Shift-Down>", lambda _event: self._extend(1))
        # Ctrl+mouse wheel changes the font size here as in the list (the window's binding is not reached).
        window.bind_zoom(self.tree)
        self.tree.bindtags((str(self.tree), self.tree.winfo_class(), str(window.root), "all"))

    def _show_next_step(self) -> None:
        """The colored button: scan what is not up to date, else sync with the golden copy, else export."""
        step, number = workbench_way.next_step(self.rows.values(), self.window._way_facts)
        if step == workbench_way.DEVICES:  # the page with the profiles, where the export starts
            self.next_button.configure(text=tr("profile.export"), style=_PRIMARY[step],
                                       command=lambda: self.window.go_station(workbench_way.DEVICES))
        elif step == workbench_way.COLLECTION:
            self.next_button.configure(text=workbench_way.counted("way.scan", number),
                                       style=_PRIMARY[workbench_way.COLLECTION],
                                       command=lambda: self.window.scan_all(outdated=True))
        else:
            self.next_button.configure(text=_with_key(tr("keys.short.cleanup_all"), "F12"),
                                       style=_PRIMARY[workbench_way.GOLDEN], command=self.window.confirm_delete)

    def more_entries(self) -> list:
        from workbench_db import name_tip

        window = self.window
        row = self.rows.get(self.selected())
        return [(tr("overview.merge"), "j", window._merge_key, True),
                (tr("overview.rename"), "F2", window._rename_key, getattr(row, "can_be_named", False), name_tip(row)),
                None, (tr("overview.sources"), "", window._sources_key, True),
                (tr("dat.menu"), "", window.open_dat, True),
                (tr("dat.check_menu"), "", lambda: window.open_dat(check=True), True), None,
                (tr("keys.short.cleanup_all"), "F12", window.confirm_delete, True),
                *window.common_entries()]

    def visible(self) -> list:
        """The rows shown, in the chosen order: all, or without the folders that hold no game file. A folder
        that goes into another (planned merge) is shown below that one, not here. With text in the search only
        what it finds: by a platform's name, or by a game it holds."""
        from workbench_db import sort_rows

        self.found, shown, self._for_games = workbench_search.shown_platforms(
            self.games, self.rows, self.window.platform_search.get(), self.window.filters["overview"])
        rows = [row for row in self.rows.values()
                if (row.has_games or row.sources or not self.hide_empty.get() or row.folder in self._kept)
                and not getattr(row, "merged_into", None) and not getattr(row, "parent", None)
                and row.folder in shown]
        return sort_rows(rows, self.sort_column, self.sort_descending)

    def _add_found(self, folder: str) -> None:
        """The games the search found on a platform, below it."""
        for game in self.found.games.get(folder, ()):
            values = {"files": _count(game.files), "marked": _count(game.marked),
                      "state": tr("game.marked") if game.discarded else ""}
            self.tree.insert(folder, "end", game.row, text=game.title, tags=("discarded" if game.discarded else "found",),
                             values=[values.get(column, "") for column in self._COLUMNS])
        if folder in self.found.more:
            self.tree.insert(folder, "end", workbench_search.more_row(folder), tags=("more",),
                             text=tr("search.more", number=_count(self.found.more[folder])))

    def sort_by(self, column: str) -> None:
        """A click on a column heading: sorts by it; a second click turns the order round. Remembered."""
        if column == self.sort_column:
            self.sort_descending = not self.sort_descending
        else:
            self.sort_column, self.sort_descending = column, False
        save_overview_sort(self.window.settings_path, self.sort_column, self.sort_descending)
        self._show_sort_arrow()
        self._fill()

    def _show_sort_arrow(self) -> None:
        from workbench_db import COLUMN_CHARACTERS, column_text

        arrow = " ▼" if self.sort_descending else " ▲"
        self.tree.heading("#0", text=tr("overview.platform") + (arrow if self.sort_column == "platform" else ""))
        for column in self._NUMERIC:
            text = column_text(column)
            if self.sort_column == column:  # close behind a long word, or the column would cut it off
                text += arrow if len(text) + len(arrow) <= COLUMN_CHARACTERS else arrow.strip()
            self.tree.heading(column, text=text)

    @staticmethod
    def _tags(row) -> tuple:
        if getattr(row, "unassignable", False):
            return ("unassignable",)  # its files fit no platform: grey, nothing to change (Merkliste 91)
        if getattr(row, "parent", None) and not getattr(row, "merged_into", None):
            return ("left_out",)  # a collection subfolder not integrated: yellow and italic (Merkliste 56)
        if row.state == "omitted":
            return ("left_out",)  # left out with n: yellow and italic as well (Merkliste 73)
        return ("changed",) if row.state == "changed" else ()

    def searched(self) -> None:
        """Something else is typed: the cursor goes to the first game found, unless a platform's name was meant."""
        from workbench_db import platform_matches

        self._fill()
        pattern = self.window.platform_search.get()
        if not self.found.games:
            return
        shown = [folder for folder in self.shown() if folder in self.rows]
        named = {folder for folder in shown if pattern.strip()
                 and platform_matches(self.rows[folder], self.rows, pattern)}
        if self.selected() in named:
            return
        self._highlight(workbench_search.first_row(self.found, shown, named.__contains__))

    def _highlight(self, row: str | None) -> bool:
        if row is None or not self.tree.exists(row):
            return False
        self.tree.selection_set(row)
        self.tree.focus(row)
        self.tree.see(row)
        self.tree.after_idle(self._show_with_heading, row)
        return True

    def _fill(self) -> None:
        """Shows the visible rows and the total; the highlighted platform stays if it is still shown."""
        from workbench_platforms import group_rows

        selected = self.selected()
        game = self.selected_game()
        before = [folder for folder in self.shown() if folder in self.rows] if self.tree.get_children() else []
        self.tree.delete(*self.tree.get_children())
        visible = self.visible()
        self._shown_games = self.found.rows()
        if game is not None and selected is None:  # a found game stays, or else its platform (the search was cleared)
            selected = game.row if game.row in self._shown_games else game.platform
        if selected in before and selected not in (names := {row.folder for row in visible}):
            place = before.index(selected)  # its row goes: the next one still there, else the one before
            selected = next((folder for folder in (*before[place:], *reversed(before[:place])) if folder in names),
                            None)
        self._group_of = {}
        # By manufacturer: a heading row with the group's sums, its platforms below it (each group can close).
        # Sorted by platform: within a manufacturer by the year the console came out, oldest first.
        grouped = group_rows(visible, by_year=self.sort_column == "platform", descending=self.sort_descending)
        for label, rows in grouped:
            group = self._MAKER + label
            self.tree.insert("", "end", group, text=label, values=self._sums(rows), tags=("maker",), open=True)
            for row in rows:
                self._group_of[row.folder] = group
                from workbench_db import OWN_ROW, own_folder_label, own_folder_row, platform_heading, rows_below

                # Every platform a heading with its folders below, the own one first (Merkliste 72).
                self.tree.insert(group, "end", row.folder, text=platform_heading(row), values=self._values(row),
                                 tags=self._tags(row), open=True)
                if row.folder in self._for_games:
                    self._add_found(row.folder)  # it is here for its games: only these, not its folders
                    continue
                self._group_of[OWN_ROW + row.folder] = group
                self.tree.insert(row.folder, "end", OWN_ROW + row.folder,
                                 text=own_folder_label(row, self.window.collection_root),
                                 values=self._values(own_folder_row(row)), tags=self._tags(row))  # Merkliste 107

                for below in rows_below(row, self.rows):  # folders that go into it, collection subfolders
                    self._group_of[below.folder] = group
                    self.tree.insert(row.folder, "end", below.folder, text=self._label(below),
                                     values=self._values(below), tags=self._tags(below))
                self._add_found(row.folder)
        visible = [row for _label, rows in grouped for row in rows]  # in the order shown
        # A line above the total, as between the games of the list.
        self.tree.insert("", "end", self._LINE, text=_LINE_TEXT, values=(_LINE_TEXT,) * len(self._COLUMNS),
                         tags=("separator",))
        self.tree.insert("", "end", self._TOTAL, text=tr("overview.total"), tags=("total",))
        totals = self._update_total()
        first = selected if selected is not None and self.tree.exists(selected) else (
            visible[0].folder if visible else None)
        if first is not None:
            self.tree.selection_set(first)
            self.tree.focus(first)
            self.tree.see(first)
            # Once the list has its size: the platform's manufacturer heading in view above it too.
            self.tree.after_idle(self._show_with_heading, first)
        filters = self.window.filters["overview"]
        self.window.status.set(
            workbench_search.status(self.found, len(visible), workbench_search.not_scanned(self.rows.values()))
            if self.window.platform_search.get().strip() or filters.of_games() else tr("overview.status", platforms=len(visible), files=_count(totals[0])))

    def _hide_empty_changed(self) -> None:
        save_hide_empty(self.window.settings_path, self.hide_empty.get())
        self._kept.clear()
        self._fill()

    def toggle_hide_empty(self) -> None:
        self.hide_empty.set(not self.hide_empty.get())
        self._hide_empty_changed()

    _TOTAL = "*total*"  # no folder name: * is not allowed in Windows names
    _LINE = "*line*"
    _MAKER = "*maker*"  # + the manufacturer's label: the heading row of a group

    def _sums(self, rows) -> tuple:
        from workbench_db import overview_totals

        return (*(_number(name, value) for name, value in zip(self._NUMERIC, overview_totals(rows, self._NUMERIC))),
                "", "", "")

    @staticmethod
    def _label(row) -> str:
        """The folder's name; the system it holds after an arrow where the name is another (SFC → snes);
        a star for own settings."""
        if getattr(row, "parent", None):
            from workbench_db import subfolder_label, subfolder_note

            note = subfolder_note(row)  # cut off where the column ends (Merkliste 266)
            return subfolder_label(row) + (f"  –  {note}" if note else "")
        from workbench_db import shown_key

        target = getattr(row, "golden_name", None) or getattr(row, "shown_system", None)
        return shown_key(row.folder) + (f"  → {target}" if target else "") + (" *" if row.has_own_config else "")

    @staticmethod
    def _values(row) -> tuple:
        from workbench_db import golden_text, state_text

        return (*(_number(name, getattr(row, name)) for name in OverviewPanel._NUMERIC),
                _when(row.last_scan), state_text(row),
                golden_text(row))

    def _update_total(self) -> list:
        """The last line: the sum of the platforms, or while searching what was found (Merkliste 273)."""
        from workbench_db import overview_totals

        totals = overview_totals(self.visible(), self._NUMERIC)
        found = workbench_search.found_totals(self.found, self._NUMERIC)
        self.tree.item(self._TOTAL, text=tr("overview.found" if found else "overview.total"),
                       values=(*("" if value is None else _number(name, value)
                                 for name, value in zip(self._NUMERIC, found or totals)), "", "", ""))
        return totals

    def set_row(self, row) -> None:
        """A platform's new numbers, for example as soon as scan all has finished it."""
        if row.folder not in self.rows:
            return
        self.rows[row.folder] = row
        if self.tree.exists(row.folder):
            from workbench_db import OWN_ROW, own_folder_label, own_folder_row, platform_heading

            heading = self.tree.exists(OWN_ROW + row.folder)  # a platform's heading (Merkliste 72)
            self.tree.item(row.folder, text=platform_heading(row) if heading else self._label(row),
                           values=self._values(row), tags=self._tags(row))
            if heading:
                self.tree.item(OWN_ROW + row.folder, text=own_folder_label(row, self.window.collection_root),
                               values=self._values(own_folder_row(row)),
                               tags=self._tags(row))  # a new name shows behind the arrow too; its numbers (107)
            group = self._group_of.get(row.folder)
            if group is not None and self.tree.exists(group):
                self.tree.item(group, values=self._sums([self.rows[folder] for folder in self.tree.get_children(group)]))
        self._update_total()
        self._show_next_step()
        self.window._refresh_way()

    def _fit_columns(self, rows) -> None:
        """Every column has room for ten characters, only the last scan for its date and time; the platform takes
        the rest (Merkliste 233). In a font whose letters differ in width no word is cut off."""
        from workbench_db import CHANGED, COLUMN_CHARACTERS, NO_GAMES_STATES, NOT_SCANNED, column_text, name_labels

        font = tkfont.nametofont("TkDefaultFont")
        texts = {column: [column_text(column)] for column in self._COLUMNS}
        from workbench_platforms import group_rows

        texts["#0"] = [tr("overview.platform"), tr("overview.total"), tr("overview.found")] + [
            label for label, _rows in group_rows(rows)]

        # A platform sits one step in, its folders two (Merkliste 72); each name as it is shown, nothing else (265).
        step = self.tree.winfo_pixels(ttk.Style(self.tree).lookup("Treeview", "indent") or 20)
        names = [step * (3 if below else 2) + font.measure(label or self._label(row)) + _CELL_PADDING
                 for row in rows for below, label in name_labels(row, self.window.collection_root)]
        texts["files"].append(_count(999999))
        for column in ("games", "marked", "removed"):
            texts[column].append(_count(99999))
        for column in ("complete", "verified"):
            texts[column].append(_percent(100))
        texts["last_scan"].append("2026-11-24 13:15")
        texts["state"] += [column_text(f"state.{state}")
                           for state in ("current", CHANGED, NOT_SCANNED, *NO_GAMES_STATES)]
        texts["golden"] += [column_text(f"golden.{state}")
                            for state in ("missing", "current", "outdated", "scraped")]
        alike = max(font.measure(text) for column in self._COLUMNS if column != "last_scan"
                    for text in ("0" * COLUMN_CHARACTERS, *texts[column]))
        gap = 2 * _CELL_PADDING + 4  # the italic letters of a folder left out lean out of their column
        widths = {column: max(font.measure(text) for text in values) + gap for column, values in texts.items()}
        widths.update({column: alike + gap for column in self._COLUMNS if column != "last_scan"})
        widths["#0"] += 32  # the arrows that close a group
        # What the names need: all of them, and nearly all of them, where a few long ones are cut off instead of
        # a column being left out (Merkliste 265).
        names = sorted(names) or [0]
        self._names_at_least = max(widths["#0"], names[(len(names) - 1) * 9 // 10])
        widths["#0"] = max(widths["#0"], names[-1])
        heading = tkfont.nametofont("TkHeadingFont")
        for key, columns in self._GROUPS:  # the heading above fits over its columns
            missing = heading.measure(tr(key)) + gap - sum(widths[column] for column in columns)
            if missing > 0:
                for column in columns:
                    widths[column] += -(-missing // len(columns))
        for column, width in widths.items():
            self.tree.column(column, width=width, stretch=column == "#0",
                             minwidth=self._names_at_least if column == "#0" else width)
        self.widths = widths
        self._choose_columns()
        self.tree.after_idle(self._draw_groups)

    # What a narrow window leaves out once the names have no room to spare, the first one first; the state of a platform and of its golden copy always
    # stay in sight (Merkliste 235).
    _SPARE = ("last_scan", "complete", "verified", "removed", "marked")

    def _choose_columns(self) -> None:
        room = self.tree.winfo_width()
        shown = list(self._COLUMNS)
        if room > 1:  # drawn already
            for column in self._SPARE:
                if self._names_at_least + sum(self.widths[name] for name in shown) + 4 <= room:
                    break
                shown.remove(column)
        if tuple(self.tree["displaycolumns"]) != tuple(shown):
            self.tree.configure(displaycolumns=shown)
        if room > 1:  # the platform takes what is left: Tk does not widen it by itself when a column goes
            width = max(room - sum(self.widths[name] for name in shown) - 4, self._names_at_least)
            if self.tree.column("#0", "width") != width:
                self.tree.column("#0", width=width)
                self.tree.after_idle(self._draw_groups)

    def _draw_groups(self) -> None:
        """The line above the headings: Delete above its two columns, Metadata and No-Intro above theirs."""
        if not self.groups.winfo_exists():
            return
        canvas = self.groups
        canvas.delete("all")
        font = tkfont.nametofont("TkHeadingFont")
        height = font.metrics("linespace") + 6
        canvas.configure(height=height)
        edges, x = {}, 0
        for column in ("#0", *self.tree["displaycolumns"]):
            width = int(self.tree.column(column, "width"))
            edges[column] = (x, x + width)
            x += width
        children = self.tree.get_children()
        box = self.tree.bbox(children[0], "files") if children else ""
        offset = box[0] - edges["files"][0] if box else 0  # the tree's own border, if any
        for key, pair in self._GROUPS:
            columns = [column for column in pair if column in edges]  # a narrow window leaves some out
            if not columns:
                continue
            left, right = edges[columns[0]][0] + offset, edges[columns[-1]][1] + offset
            canvas.create_text((left + right) / 2, height / 2 - 1, text=tr(key), fill=_WHITE, font=font)
            canvas.create_line(left + 6, height - 2, right - 6, height - 2, fill=_LINE_COLOR)

    def set_rows(self, rows) -> None:
        """New numbers for every platform; the page stays as it is otherwise."""
        self.rows = {row.folder: row for row in rows}
        self.games.forget()
        self._fit_columns(rows)
        self._fill()

    def _show_with_heading(self, folder: str) -> None:
        if not self.tree.winfo_exists() or not self.tree.exists(folder):
            return
        self.tree.see(folder)
        group = self._group_of.get(folder)
        if group and self.tree.exists(group):
            self.tree.see(group)  # above the platform: both in view
            self.tree.see(folder)  # a long group: rather the platform than its heading

    def shown(self) -> tuple:
        """The platforms in the order shown (without the manufacturers' headings; a folder that goes into
        another right after that one), then line and total."""
        from workbench_db import OWN_ROW

        def below(item):  # the row of the platform's own folder is no platform of its own (Merkliste 72)
            return (item, *(child for child in self.tree.get_children(item)
                            if not child.startswith(OWN_ROW) and not workbench_search.is_search_row(child)))

        return tuple(shown for top in self.tree.get_children()
                     for item in (self.tree.get_children(top) if top.startswith(self._MAKER) else (top,))
                     for shown in below(item))

    def _cursor(self) -> str | None:
        """The highlighted row; of several the one chosen last, for the keys that work on one alone."""
        selection = self.tree.selection() if self.tree.get_children() else ()
        if not selection:
            return None
        return self.tree.focus() if self.tree.focus() in selection else selection[0]

    def selected(self) -> str | None:
        from workbench_db import own_row_folder

        row = self._cursor()
        folder = own_row_folder(row) if row is not None else None
        return folder if folder in self.rows else None

    def selected_rows(self) -> tuple:
        """All rows chosen with Ctrl or Shift, without the headings of the manufacturers, line and total."""
        if not self.tree.get_children():
            return ()
        return tuple(row for row in self.tree.selection()
                     if row not in (self._LINE, self._TOTAL) and not row.startswith(self._MAKER))

    def _extend(self, step: int) -> str:
        """Shift with an arrow: all rows from where the choice began up to the next one, as in Windows."""
        order = []

        def walk(parent) -> None:
            for row in self.tree.get_children(parent):
                order.append(row)
                if self.tree.item(row, "open"):
                    walk(row)

        walk("")
        at = self.tree.focus()
        if at not in order:
            return "break"
        if len(self.tree.selection()) < 2 or self._anchor not in order:
            self._anchor = at
        row = order[max(0, min(len(order) - 1, order.index(at) + step))]
        first, last = sorted((order.index(self._anchor), order.index(row)))
        self.tree.selection_set(order[first:last + 1])
        self.tree.focus(row)
        self.tree.see(row)
        return "break"

    def selected_game(self):
        """The found game the cursor stands on; None on every other row."""
        row = self._cursor()
        if row is None or not workbench_search.is_game_row(row):
            return None
        return self._shown_games.get(row)

    def select(self, folder: str) -> None:
        """Highlights the platform, if it is shown (a renamed one, say)."""
        if self.tree.exists(folder) and folder in self.rows:
            self.tree.selection_set(folder)
            self.tree.focus(folder)
            self.tree.see(folder)
            self.tree.after_idle(self._show_with_heading, folder)  # after the same for the first platform

    def _open_clicked(self, event) -> str | None:
        from workbench_db import own_row_folder

        row = self.tree.identify_row(event.y)
        if own_row_folder(row) not in self.rows and not workbench_search.is_search_row(row):  # a maker, the total: Tk opens or closes it
            return None
        self.tree.selection_set(row)
        self.open()
        return "break"

    def open(self, rescan: bool = False, full: bool = False) -> None:
        folder, game = self.selected(), self.selected_game()
        row = self._cursor()
        if game is not None:
            folder = game.platform
        elif row is not None and workbench_search.is_more_row(row):
            folder = workbench_search.more_platform(row)
        if folder is None or (self.window._batch is not None or self.window._busy is not None):
            return
        if game is not None:
            self.window.open_platform(folder, at=game)
            return
        if getattr(self.rows[folder], "unassignable", False):  # Merkliste 91
            from workbench_distribute import list_file

            self.window.status.set(tr("overview.unassignable_locked", folder=folder,
                                      file=list_file(self.window.collection_root)))
            return
        if self.rows[folder].state in ("no_games", "omitted"):  # never scanned, never opened
            self.window.status.set(tr("overview.no_games_locked", platform=folder))
            return
        row = self.rows[folder]
        if row.parent and not row.merged_into and not rescan:  # not integrated: what it holds (Merkliste 55)
            from workbench_db import subfolder_contents

            root = self.window.collection_root
            try:
                text = self.window._wait_for(lambda: subfolder_contents(root, folder))
            except OSError as error:
                messagebox.showerror(tr("subfolder.contents_title"), str(error), parent=self.window.root)
                return
            messagebox.showinfo(tr("subfolder.contents_title"), text, parent=self.window.root)
            return
        if row.parent:  # an integrated collection subfolder: its platform opens, with it
            folder = row.merged_into or row.parent
        self.window.open_platform(folder, rescan=rescan, full=full)

    def scan_menu(self, full: bool = False) -> tk.Menu:
        """What a scan reads: the highlighted platform, all, or what is outdated (Merkliste 141); below that the
        same for Deep Scan (167). full: only the choices of Deep Scan, for d."""
        if getattr(self, "_scan_menu", None) is not None:
            self._scan_menu.destroy()

        def choices(parent, full: bool) -> tk.Menu:
            menu = tk.Menu(
                parent, tearoff=False, background=_DARK_GRAY, foreground=_WHITE, activebackground=_SELECTED,
                activeforeground=_WHITE, disabledforeground=_LIGHT_GRAY, font=tkfont.nametofont("TkDefaultFont"))
            menu.add_command(label=tr("overview.scan_one"), command=lambda: self.scan(full),
                             state="normal" if self.selected() is not None else "disabled")
            menu.add_command(label=tr("overview.scan_all"), command=lambda: self.window.scan_all(full=full))
            menu.add_command(label=tr("overview.scan_outdated"),
                             command=lambda: self.window.scan_all(full=full, outdated=True))
            return menu

        menu = self._scan_menu = choices(self.frame, full)
        if not full:
            menu.add_separator()
            menu.add_cascade(label=tr("overview.full"), menu=choices(menu, True))
        return menu

    def _fit_version(self, width: int) -> None:
        """In a narrow window with a large font the version makes room for the buttons."""
        title = self.version_label.master.winfo_children()[0].winfo_reqwidth()
        widest = max(widget.winfo_reqwidth() for widget in self.controls.items)
        fits = width - title - self.version_label.winfo_reqwidth() - 32 >= widest
        if fits != bool(self.version_label.winfo_manager()):
            if fits:
                self.version_label.pack(side="left", padx=(16, 16))
            else:
                self.version_label.pack_forget()

    def show_scan_menu(self, full: bool = False) -> None:
        """Scan, and d for Deep Scan: the menu below the button."""
        if self.window._batch is not None or self.window._busy is not None:
            return
        button, menu = self.scan_button, self.scan_menu(full)
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            menu.grab_release()

    def scan(self, full: bool = False) -> None:
        """r, F5 and Scan, One: the highlighted platform is scanned here, in the overview; Enter opens it."""
        folder = self.selected()
        if folder is None or (self.window._batch is not None or self.window._busy is not None):
            return
        if self.rows[folder].state in ("no_games", "omitted"):
            self.window.status.set(tr("overview.no_games_locked", platform=folder))
            return
        if self.rows[folder].parent:  # a collection subfolder: its platform, with it if integrated
            folder = self.rows[folder].merged_into or self.rows[folder].parent
        self.window.scan_all(only=folder, full=full)

    def toggle_no_games(self) -> None:
        """Key n: the highlighted folder holds no games (or does again)."""
        from workbench_db import toggle_no_games

        folder = self.selected()
        if folder is None or (self.window._batch is not None or self.window._busy is not None):
            return
        if self.rows[folder].parent:
            self.window.status.set(tr("subfolder.only_j", folder=folder))
            return
        row = toggle_no_games(self.window.collection_root, folder, self.window.config_loader())
        # Where Hide empty is on it stays in sight until the page opens anew, so that n can be pressed again.
        self._kept.add(folder)
        note = (tr("overview.no_games_hidden", platform=folder)
                if row.state in ("no_games", "omitted") and self.hide_empty.get() else "")
        if row.state not in ("no_games", "omitted") or self.rows[folder].merged_into or any(
                other.merged_into == folder for other in self.rows.values()):
            # A merge changed with it, or it may join one again (sms into mastersystem): the rows anew.
            window = self.window
            window.show_overview()
            if window.overview_panel is not None:
                window.overview_panel._kept |= self._kept
                window.overview_panel._fill()
                window.overview_panel.select(folder)
            window.status.set(note)
            return
        self.rows[folder] = row
        self.window._overview_rows = (self.window.collection_root, list(self.rows.values()))
        self._fill()
        self._show_next_step()  # neither the button nor the way on top counts it any more (Merkliste 231)
        self.window._refresh_way()
        self.window.status.set(note)

    def set_scanning(self, scanning: bool) -> None:
        """While all platforms are scanned, only Cancel works."""
        for widget in self.buttons:
            widget.state(["disabled"] if scanning else ["!disabled"])
        self.controls.show(self.cancel_button, scanning)


def _count(value) -> str:
    return "–" if value is None else f"{value:,}".replace(",", "\u202f")


def _percent(value) -> str:
    return "–" if value is None else f"{value}\u202f%"


def _number(column: str, value) -> str:
    """A cell of the overview: Metadata complete and the verified games in percent, the others as a count."""
    return _percent(value) if column in ("complete", "verified") else _count(value)


def _when(moment: str | None) -> str:
    if not moment:
        return tr("overview.never")
    return moment.replace("T", " ")[:16]


class ReviewWindow:
    _starting = False  # while the game repository of the last time opens at the start (Merkliste 313)

    def __init__(
        self, analyze, directory: Path | None, scope: str | None = None, settings_path: Path = SETTINGS_PATH,
        config_file=None, config_loader=None, practice: Path | None = None,
    ):
        self.settings_path = settings_path
        # --tutorial: the practice folder, Path() while the program has to ask for its place; None without it.
        self.practice = practice
        # The ConfigFile from rom_cleanup_workbench.py; without one, the settings are not offered.
        self.config_file = config_file
        self.settings_panel = None
        self._settings_from_overview = False  # s in the overview: closing the settings goes back there
        self.folder_panel = None
        self.keys_panel = None  # all keys, on F1 or ?
        self.dat_panel = None  # No-Intro's lists, over the overview
        self._check_marks: dict = {}  # (size, shown) -> the mark of a verified file
        self._marks_shown = False  # whether the platform shown has a list
        self.info_panel = None  # the game view (i) or the gamelist report (g)
        self.scrape_stop = None  # the event that stops a run with ScreenScraper, while one runs
        self._reopen_list = False  # what came from ScreenScraper was discarded behind the settings
        self.golden_panel = None  # g in the overview: the golden copy, one row per folder
        self.profile_form = None  # a profile's form on the golden copy's page
        self.edit_panel = None  # the form for a game's information (e in the game view)
        self._game_info = {}  # rom -> what the database knows about it (gamelist.xml, media)
        self.list_sort = load_list_sort(settings_path)  # "name" or "genre" (a click on the heading)
        self.overview_panel = None
        self._batch = None  # the running scan of all platforms: (queue, cancel flag)
        self._merge_source = None  # j in the overview: the platform to merge, until j on the target
        self._case_hints: set[Path] = set()  # roms folders whose hint on case twins was shown in this run
        self._choosing_source = False  # Collections... > Add: the folder choice picks the collection to include
        self._wait_note = None  # the yellow line of _overview_key_waits
        self._busy = None  # "reading" or "writing" while merge, enrich or F12 for all work in the background
        self._waiting = False  # _wait_for: a short job runs in a thread, the window only redraws meanwhile
        # The roms folder of the collection; None while a folder is open on its own.
        self.collection_root = None
        self._opened_at = None  # the game of the search the platform was opened at: Esc leads back to it
        self._go_to = None  # the same until the list has gone there
        self._from_hit = False  # its view lies on the list: Esc leads straight back to the search (Merkliste 253)
        self._overview_rows = None  # (roms folder, rows) of the last overview: kept for the way back (Merkliste 61)
        self.config_loader = config_loader
        self.analyze = analyze
        self.directory = directory
        self.review = None
        self._blink_job = None
        self.had_errors = False
        self.font_size = _FONT_SIZE
        self._analysis = None
        self._workers = []
        self._progress = None
        workbench_font.register()  # before Tk asks for its fonts
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            raise RuntimeError(str(error)) from error
        self.font_size = min(_MAX_FONT_SIZE, max(_MIN_FONT_SIZE, load_font_size(settings_path)
                                                 or self._usual_font_size()))
        self.root.title("Rom Cleanup Workbench")
        self._use_icon()
        self.root.geometry("{}x{}".format(*self._start_size()))
        self.root.minsize(_MIN_WIDTH, _MIN_HEIGHT)
        # Each page's filters; a platform's list opens with every game (scope: a state chosen at startup).
        self.filters = {place: workbench_filter.Filters() for place in ("list", "overview", "golden", "games", "devices",
                                                                          "device")}
        self.filters["list"].state = scope if scope in workbench_filter.LIST_STATES else None
        self.list_filter = workbench_filter.ListFilter(self.filters["list"])
        # z: only the games' heading rows, without their files (remembered for the next start).
        self.compact = tk.BooleanVar(self.root, load_compact(settings_path))
        self.status = tk.StringVar(self.root)
        self.info = tk.StringVar(self.root)
        self.folder = tk.StringVar(self.root)
        self.search = tk.StringVar(self.root)
        # The same field filters the platforms in the overview and on the golden copy's page (Merkliste 143).
        self.platform_search = tk.StringVar(self.root)
        self.golden_search = tk.StringVar(self.root)
        self.devices_search = tk.StringVar(self.root)
        self._watch = None  # what is known about the devices (workbench_devices.Watch)
        self.games_search = tk.StringVar(self.root)  # on the page of a golden copy's folder
        self._search_job = None
        self._striped = set()
        self._group_ids = {}
        self._games = {}
        self._file_ids = {}
        self._files = {}
        # Open questions, the newest last: each (frame, answer variable, values, index for Esc).
        self._questions = []
        _WINDOWS[str(self.root)] = self
        self.root.bind("<Destroy>", lambda event: _WINDOWS.pop(str(self.root), None) if event.widget is self.root else None,
                       add="+")

        self._way_facts = None  # way_facts of the overview shown last, for the way on top
        self._bar_on = False  # the bar in the status row belongs to work that runs
        self._gc_later, self._tidied = None, time.monotonic()  # when memory is tidied up again, and when it was
        self._zoom_steps, self._zoom_waits = 0, False
        self._build_widgets()
        workbench_font.loaded()
        self._fit_bottom_row()
        self._show_directory()
        self.tree.focus_set()
        self._use_dark_title_bar()

    def _show_directory(self, platform: str | None = None) -> None:
        """The folder in the title row; below it "Platform: nes" while a platform's list is shown."""
        self.folder.set(folder_line(self.directory, self.collection_root, short=True))
        self.info.set(platform or "")
        from workbench_db import gamelist_summary

        self.gamelist_info.set(gamelist_summary(self.directory) if platform else "")
        if self.gamelist_info.get():
            self.gamelist_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        else:
            self.gamelist_label.grid_remove()
        if platform:
            self.platform_label.pack(side="left", padx=(0, 6), before=self.info_label)
        else:
            self.platform_label.pack_forget()
        self._refresh_filter()  # its hint names the platform

    def _clear(self) -> None:
        self.review = None
        self._files = {}
        self._game_info = {}
        self.tree.delete(*self.tree.get_children())
        self._hide_nothing_to_do()
        self._show_directory()

    def start_analysis(self, rescan: bool = False, full: bool = False) -> None:
        """Analyzes in the background, so that the window does not hang while reading large ZIPs.

        If an analysis is already running, it is replaced: Its result no longer counts.
        rescan (F5): a platform of a collection is read again instead of taken from its database.
        """
        if self.directory is None:
            return
        self._clear()
        self.status.set(tr("window.analyzing"))
        self._progress = None
        self._place_bar(counting=True)
        # If garbage collection cleans up Tk objects in the background thread, Tcl crashes.
        gc.disable()
        answer = queue.Queue()
        self._analysis = answer
        self._refresh_frame()
        worker = threading.Thread(target=self._analyze_in_background, args=(self.directory, answer, rescan, full),
                                  daemon=True)
        self._workers.append(worker)
        worker.start()
        self.root.after(100, self._poll_analysis, answer)

    def _analyze_in_background(self, directory: Path, answer: queue.Queue, rescan: bool = False,
                               full: bool = False) -> None:
        def report(done: int, total: int) -> None:
            if answer is not self._analysis:
                raise _AnalysisReplaced  # Stops the replaced analysis at the next game.
            # Only remember it: Only the main thread may touch Tk, _poll_analysis shows the state.
            self._progress = (done, total)

        try:
            answer.put((_call_analyze(self.analyze, directory, report, rescan, full), None))
        except Exception as error:  # Every error must reach the window, otherwise it would stay at "Analyzing".
            answer.put((None, str(error) or type(error).__name__))

    def _poll_analysis(self, answer: queue.Queue) -> None:
        if answer is not self._analysis:
            return
        try:
            review, error = answer.get_nowait()
        except queue.Empty:
            if self._progress:
                done, total = self._progress
                self.status.set(tr("window.analyzing_progress", done=done, total=total))
                self.bottom_progress.configure(value=done, maximum=max(total, 1))
            self.root.after(100, self._poll_analysis, answer)
            return
        self._hide_bar()
        self._analysis = None
        self._enable_gc_when_idle()
        self._finish_analysis(review, error)

    def _enable_gc_when_idle(self) -> None:
        """A replaced analysis may also still be running, for example in a large ZIP. The watch over the devices runs
        as long as their page is open: until it ends, only this thread tidies up, once a minute. Its own thread would
        wait for ever for Tk when it met what is left of a closed form (Merkliste 297)."""
        if self._gc_later is not None:
            self.root.after_cancel(self._gc_later)
            self._gc_later = None
        self._workers = [worker for worker in self._workers if worker.is_alive()]
        watching = self._watch is not None and self._watch.alive()
        if self._workers or watching:
            if watching and not self._workers and time.monotonic() - self._tidied > 60 and not self._watch.comparing():
                gc.collect()
                self._tidied = time.monotonic()
            self._gc_later = self.root.after(100 if self._workers else 1000, self._enable_gc_when_idle)
        elif self._analysis is None:
            gc.enable()

    def _finish_analysis(self, review, error: str | None) -> None:
        self._refresh_frame()  # the way is open again
        if error:
            self._go_to = None
            self._clear()
            self.status.set(tr("window.analysis_failed", error=error))
            messagebox.showerror(tr("window.analysis_failed_title"), error, parent=self.root)
        else:
            self.show_review(review)

    def analyze_now(self) -> None:
        """Analyzes without a background thread."""
        self.show_review(self.analyze(self.directory))

    def show_review(self, review) -> None:
        self.tree.selection_set(())
        self.review = review
        # Read again every time: The file may have changed in another window since.
        review.confirm_save_files(review.confirmed_saves(self.settings_path))
        # Each file keeps its row ID, so that the selection survives moving.
        self._group_ids = {}
        self._games = {}  # heading row -> game
        self._file_ids = {}
        self._marks_shown = any(entry.checked is not None for result in review.results
                                for entry in (*result.keep, *result.marked))
        self._files = {}
        for group_index, result in enumerate(review.results):
            self._group_ids[id(result)] = f"g{group_index}"
            self._games[f"g{group_index}"] = result
            for file_index, entry in enumerate(result.keep + result.marked):
                row = f"g{group_index}f{file_index}"
                self._file_ids[id(entry)] = row
                self._files[row] = (result, entry)
        from workbench_db import load_game_info, platform_label

        self._game_info = load_game_info(self.directory)
        self.list_filter.read(review.results, self._game_info)
        self._show_name_column()
        self._show_directory(platform_label(self.directory) or None)
        game, self._go_to = self._go_to, None
        result, entry = workbench_search.place_of(self.collection_root, review.results, game) if game else (None, None)
        if result is not None:  # what is typed and chosen for this list must not hide the game
            self.search.set("")
            self.filters["list"].clear()
        self._show_all_groups()
        if result is None or not self._show_game(result, entry):
            self._select_first_file()
            if game is not None:
                if self._search_job is not None:  # it would write the usual status over the message
                    self.root.after_cancel(self._search_job)
                    self._search_job = None
                self.status.set(tr("search.gone", game=game.title))
        else:
            self._from_hit = True
            self.open_info("game")

    def _show_game(self, result, entry) -> bool:
        """Highlights the file the search found, or its game where the list shows only the games."""
        group = self._group_ids[id(result)]
        row = group if self.compact.get() else self._file_ids[id(entry)]
        if not self.tree.exists(row):
            return False
        self._restore_selection([row])
        self.tree.see(group)
        self.tree.see(row)
        return True

    def _may_discard_changes(self, question: str) -> bool:
        if self.review is None or not self.review.unsaved_moves():  # in a collection k and x are saved
            return True
        return messagebox.askyesno(tr("window.discard_title"), question, default="no", parent=self.root)

    def reanalyze(self) -> None:
        if self._overview_keys_work():  # r and F5 in the overview scan the highlighted platform, there
            self.overview_panel.scan()
        elif not self._list_locked() and self._may_discard_changes(tr("window.discard_reanalyze")):
            self.start_analysis(rescan=True)

    def show_credits(self) -> None:
        """c: who had the idea and who programmed it, the license and the warning, in the window."""
        if not self._questions:  # not on top of an open question
            message = tr("credits.text") + "\n\n" + tr("credits.license")
            messagebox.showinfo(tr("credits.title"), message, parent=self.root)

    def choose_directory(self) -> None:
        """Folder... and f in the overview: another game repository. With two or more known a small menu
        offers them by name; "Other..." (or the only one) chooses the folder in place of the list."""
        from workbench_state import known_repositories

        if self.config_loader is not None and self.overview_panel is None and self.review is not None:
            self.status.set(tr("folder.only_overview"))  # in a platform: Esc leads to the overview first
            return
        if self.overview_panel is not None and (self._questions or self.folder_panel is not None
                                                or self.dat_panel is not None):
            return
        if self._busy is not None or self._batch is not None:
            return  # nothing else while work runs in the background
        known = known_repositories(self.settings_path) if self.config_loader is not None else []
        if len(known) >= 2:
            answer = self.ask("question", tr("repository.switch_title"), tr("repository.switch_question"),
                              (*((repository.name, repository.folder) for repository in known),
                               ("repository.other", "other"), ("settings.cancel", None)), known[0].folder)
            if answer is None:
                return
            if answer != "other":
                self.open_folder(Path(answer))
                return
        if self.overview_panel is not None and not self._questions and self.folder_panel is None:
            self.close_overview()
        elif self._list_locked() or not self._may_discard_changes(tr("window.discard_folder")):
            return
        if self.config_loader is not None:
            self.show_setup()
            return
        panel = self.folder_panel = FolderPanel(self, self.directory or self.practice)
        self._show_panel(panel.frame)
        panel.tree.focus_set()

    def show_setup(self, roms: Path | None = None, note: str = "") -> None:
        """The page that sets up a game repository, or opens an existing one (Merkliste 328)."""
        if self.folder_panel is not None:
            self.close_folder_panel(overview=False)
        panel = self.folder_panel = SetupPanel(self, roms, self.practice, note)
        self._show_panel(panel.frame)
        self.status.set(tr("setup.status"))
        panel.focus()

    def ask_practice_place(self) -> None:
        """The first start of the tutorial: where to put the practice collection (Merkliste 159)."""
        from make_tutorial_collection import place_below

        place = place_below(Path.home())
        answer = self.ask("question", tr("tutorial.title"), tr("tutorial.question", folder=place),
                          (("tutorial.here", "here"), ("tutorial.elsewhere", "elsewhere"), ("settings.cancel", None)),
                          "here")
        if answer == "here":
            self.make_practice(place)
        elif answer == "elsewhere":
            self._show_folder_panel(Path.home(), lambda folder: self.make_practice(place_below(folder)),
                                    self.ask_practice_place)
            self.status.set(tr("tutorial.choose"))
        else:
            self.root.destroy()

    def _show_folder_panel(self, start: Path, on_chosen=None, on_close=None) -> None:
        """The folder choice in place of the list; with on_chosen the folder goes there."""
        def then(action):
            def run(*values):
                self.close_folder_panel()
                self.root.after_idle(action, *values)
            return run

        panel = self.folder_panel = FolderPanel(self, start, then(on_chosen) if on_chosen else None,
                                                then(on_close) if on_close else None)
        self._show_panel(panel.frame)
        panel.tree.focus_set()

    def make_practice(self, place: Path) -> None:
        from make_tutorial_collection import open_practice
        from rom_cleanup_workbench import tutorial_language
        from workbench_state import save_practice

        try:
            self.practice = open_practice(place, tutorial_language(self.config_file.own if self.config_file else None))
            save_practice(self.settings_path, self.practice)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("tutorial.title"), str(error), parent=self.root)
            self.root.after_idle(self.ask_practice_place)
            return
        self.begin_practice()

    def begin_practice(self) -> None:
        """Lesson 1: no game repository yet, so the first page opens; its choice begins in the practice folder."""
        if self.config_file is not None:
            self.config_file.follow(self.practice)
        self.show_setup(note=tr("tutorial.begin", folder=self.practice))

    def folder_chosen(self, folder: Path) -> None:
        source = self._choosing_source
        self.close_folder_panel()
        if source:
            self.add_source(folder)
        else:
            self.open_folder(folder)

    def open_folder(self, folder: Path) -> None:
        """A game repository or a roms folder opens its overview; any other folder is refused with a note
        (there is no analysis of a folder on its own any more).

        A roms folder without a game repository first gets one (a question). A platform folder of a
        collection opens as part of it, so that Esc leads to its overview. The next start without a
        folder opens the game repository (its overview).
        """
        from workbench_db import (
            collection_root, in_use_message, is_collection, originals_of, other_system_message, start_folder,
        )

        if self.config_loader is not None:
            refused = other_system_message(folder)  # created under the other operating system (Merkliste 98)
            if refused is not None:
                messagebox.showerror(tr("repository.title"), refused, parent=self.root)
                self.directory = None
                self.status.set(tr("window.choose_folder_status"))
                return
            originals = originals_of(folder)
            if originals is None and is_collection(folder):
                self.offer_repository(Path(folder))
                return
            if originals is not None:
                if not originals.is_dir():
                    messagebox.showerror(tr("repository.title"), tr("repository.no_originals", originals=originals),
                                         parent=self.root)
                    return
                folder = originals
            if not is_collection(folder) and collection_root(folder) is None:
                messagebox.showinfo(tr("repository.title"), tr("folder.no_collection", folder=folder),
                                    parent=self.root)
                self.directory = None
                self.status.set(tr("window.choose_folder_status"))
                return
            in_use = in_use_message(folder)  # open in another program (Merkliste 313)
            if in_use is not None:
                messagebox.showerror(tr("repository.title"), in_use, parent=self.root)
                if self._starting:  # started twice by mistake: the first one is there, this one goes
                    self.root.destroy()
                    return
                self.directory = None
                self.status.set(tr("window.choose_folder_status"))
                return
            if self.config_file is not None:
                self.config_file.follow(folder)  # the tutorial's settings, or one's own (Merkliste 157)
            # a platform of a collection: the game repository, for the overview
            save_last_collection(self.settings_path, start_folder(folder))
        if self.config_loader is not None and is_collection(folder):
            self.collection_root = folder
            self.show_overview()
        else:
            self.collection_root = collection_root(folder) if self.config_loader is not None else None
            self.directory = folder
            self.start_analysis()

    def offer_repository(self, roms: Path) -> None:
        """A roms folder without a game repository next to it: open the one known elsewhere (Merkliste 214), else
        the page that sets one up, with this folder filled in."""
        known = known_repository_of(self.settings_path, roms)
        if known is not None:
            answer = self.ask("question", tr("repository.title"),
                              tr("repository.known", roms=roms, folder=known.folder),
                              (("repository.open", "open"), ("repository.another", "another"),
                               ("settings.cancel", None)), "open")
            if answer == "open":
                self.open_folder(known.folder)
                return
            if answer != "another":
                self.status.set(tr("window.choose_folder_status"))
                return
        self.show_setup(roms)

    def create_repository(self, folder: Path, roms: Path, name: str | None = None) -> bool:
        """Creates the game repository (a 0.24 database is copied, with a note) and opens its overview; False if
        that failed: the page with what was typed stays."""
        from workbench_db import DATABASE_FOLDER, create_repository

        try:
            repository, taken_over = create_repository(folder, roms, name)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("repository.title"), str(error), parent=self.root)
            return False
        self.close_folder_panel(overview=False)
        if taken_over:
            messagebox.showinfo(tr("repository.title"), tr("repository.taken_over", database=repository.database,
                                                           old=roms / DATABASE_FOLDER), parent=self.root)
        self.open_folder(repository.folder)
        self.status.set(tr("repository.created", folder=repository.folder))
        return True

    # The overview -----------------------------------------------------------------------------

    def back_to_overview(self) -> None:
        """Esc or Overview in a platform: the overview, with only that platform computed again (Merkliste 61)."""
        self.show_overview(back_from=self.directory)

    def show_overview(self, back_from: Path | None = None) -> None:
        """The platforms of the collection in place of the list; the numbers come from the database. back_from:
        the platform shown so far; the rows of the last overview are kept and only its own computed again. It is
        the one highlighted (Merkliste 207)."""
        from workbench_db import folder_key, overview, refresh_rows

        if self.collection_root is None or self._questions:
            return
        if self.review is not None and not self._may_discard_changes(tr("window.discard_folder")):
            return
        cached = self._overview_rows if self._overview_rows and self._overview_rows[0] == self.collection_root \
            else None
        self._analysis = None  # a running analysis no longer counts
        self._merge_source = None
        self._hide_bar()
        self._clear()
        self.directory = self.collection_root
        self._show_directory()
        note = self._show_banner(tr("overview.loading"), "#1f6feb")  # it takes seconds on a NAS
        bar = self._place_bar()
        try:
            config = self.config_loader()
            root = self.collection_root
            if cached is not None and back_from is not None and back_from != root:
                rows, self._way_facts = self._wait_for(
                    lambda: (refresh_rows(root, config, cached[1], back_from), workbench_way.way_facts(root)))
            else:
                rows, self._way_facts = self._wait_for(
                    lambda: (overview(root, config), workbench_way.way_facts(root)))
            self._overview_rows = (root, rows)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("window.analysis_failed_title"), str(error), parent=self.root)
            return
        finally:
            note.destroy()
            if self._busy is None:  # the bar of work in the background stays
                bar.stop()
                self._hide_bar()
        self.close_keys()
        self.close_overview()
        panel = self.overview_panel = OverviewPanel(self, rows)
        self._show_panel(panel.frame)
        panel.tree.focus_set()
        self._from_hit = False
        game, self._opened_at = self._opened_at, None
        if back_from is not None and back_from != self.collection_root:
            if game is None or not panel._highlight(game.row):  # back to the game of the search
                panel.select(folder_key(self.collection_root, back_from))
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
        messagebox.showwarning(tr("overview.case_title"), message,
                               parent=self.root)

    def close_overview(self) -> None:
        if self.overview_panel is None:
            return
        # The rows as shown, with what scanning in the overview changed: the way back starts from them.
        self._overview_rows = (self.collection_root, list(self.overview_panel.rows.values()))
        self.close_keys()
        self.overview_panel.frame.destroy()
        self.overview_panel = None
        self._hide_panel()

    def scan_all(self, only: str | None = None, full: bool = False, outdated: bool = False) -> None:
        """Scans every platform in the background (with only: that one, r; outdated: those that changed or were
        never scanned; full: every file is read again); each is saved at once; nothing
        is deleted. The overview stays."""
        from workbench_db import ScanCancelled, scan_all

        panel = self.overview_panel
        if panel is None or self._batch is not None or self._busy is not None:
            return
        answer, cancel, state = queue.Queue(), threading.Event(), {"rows": queue.Queue(), "only": only}
        self._batch = (answer, cancel)
        state["banner"] = self._show_banner(tr("scan_all.patience")) if only is None else None
        root = self.collection_root
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            self._batch = None
            messagebox.showerror(tr("window.analysis_failed_title"), str(error), parent=self.root)
            return

        def report(platform, number, count, done, total):
            if cancel.is_set():
                raise ScanCancelled
            state["now"] = (platform, number, count, done, total)

        def work():
            try:
                answer.put(("done", scan_all(root, full=full, progress=report, config=config,
                                             finished_row=state["rows"].put, only=only, outdated=outdated)))
            except ScanCancelled:
                answer.put(("cancelled", None))
            except Exception as error:  # every error must reach the window
                answer.put(("error", str(error) or type(error).__name__))

        panel.set_scanning(True)
        self._refresh_locks()
        self._place_bar(counting=True)
        gc.disable()  # as for the analysis: Tk objects must not be collected in the worker thread
        worker = threading.Thread(target=work, daemon=True)
        self._workers.append(worker)
        worker.start()
        self.root.after(100, self._poll_scan_all, answer, state)

    def cancel_scan_all(self) -> None:
        if self._batch is not None:
            self._batch[1].set()

    def _poll_scan_all(self, answer: queue.Queue, state: dict) -> None:
        if self._batch is None or self._batch[0] is not answer:
            return
        while not state["rows"].empty():  # each finished platform at once
            row = state["rows"].get_nowait()
            if self.overview_panel is not None:
                self.overview_panel.set_row(row)
        try:
            outcome, value = answer.get_nowait()
        except queue.Empty:
            if "now" in state:
                platform, number, count, done, total = state["now"]
                self.status.set(tr("overview.scanning", platform=platform, done=done, total=total,
                                   number=number, count=count))
                value, maximum = scan_share(number, count, done, total)
                self.bottom_progress.configure(value=value, maximum=maximum)
            self.root.after(100, self._poll_scan_all, answer, state)
            return
        self._batch = None
        if state.get("banner") is not None:
            state["banner"].destroy()
        self._hide_bar()
        self._refresh_locks()
        self._enable_gc_when_idle()
        self.show_overview()
        if state["only"] is not None and self.overview_panel is not None:
            self.overview_panel.select(state["only"])
        if outcome == "error":
            messagebox.showerror(tr("window.analysis_failed_title"), value, parent=self.root)
        elif outcome == "cancelled":
            self.status.set(tr("overview.scan_cancelled"))
        else:
            self.status.set(tr("overview.scan_finished", count=len(value)))

    def open_platform(self, folder: str, rescan: bool = False, full: bool = False, at=None) -> None:
        """at: the game of the search (workbench_search.FoundGame) the list opens at."""
        self.close_overview()
        from workbench_db import folder_path

        self._opened_at = self._go_to = at
        self._from_hit = False
        self.search.set("")  # every platform opens with all of its games
        self.filters["list"].clear()
        self.directory = folder_path(self.collection_root, folder)
        self.start_analysis(rescan=rescan, full=full)

    def close_folder_panel(self, overview: bool = True) -> None:
        """overview: back to it where it was open before; not where another repository opens next."""
        if self.folder_panel is None:
            return
        self.folder_panel.frame.destroy()
        self.folder_panel = None
        self._choosing_source = False
        self._hide_panel()
        if overview and self.review is None and self._analysis is None and self.collection_root is not None:
            self.show_overview()  # Cancel from the overview goes back to it

    def _show_panel(self, frame) -> None:
        """Puts the settings or the folder choice in place of the list and locks everything that acts on it."""
        self._hide_nothing_to_do()
        self.list_frame.pack_forget()
        frame.pack(fill="both", expand=True)
        self._refresh_locks()
        self._grow_to_fit()

    def _grow_to_fit(self) -> None:
        """A low window grows until every field of a panel fits; closing the panel restores the old minimum."""
        self.root.update_idletasks()
        width, height = self.root.minsize()
        self.root.minsize(width, max(height, min(self.root.winfo_reqheight(), self.root.winfo_screenheight())))

    def _hide_panel(self) -> None:
        """Brings the file list back, as it was."""
        self.list_frame.pack(fill="both", expand=True)
        self._refresh_locks()
        self._fit_bottom_row()  # Back to the usual minimum size.
        if self.review is not None and self._analysis is None:
            self._show_all_groups()  # Also brings back "Nothing to do." if it applies.
        self.tree.focus_set()

    def _apply_font(self) -> None:
        # All ttk elements get their font from these named Tk fonts.
        for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkCaptionFont"):
            tkfont.nametofont(name).configure(family=_FONT_FAMILY, size=self.font_size, weight="normal")

    def _row_height(self) -> int:
        return tkfont.nametofont("TkDefaultFont").metrics("linespace") + 6

    def _line_height(self) -> int:
        """One empty line in the window's font (the blank line before the list)."""
        return tkfont.nametofont("TkDefaultFont").metrics("linespace")

    def change_font_size(self, steps: int) -> None:
        """Changes the font size in the whole window, including the row height of the list."""
        size = min(_MAX_FONT_SIZE, max(_MIN_FONT_SIZE, self.font_size + steps))
        if size == self.font_size:
            return
        self.font_size = size
        save_font_size(self.settings_path, size)  # the next start opens with it (Merkliste 115)
        self._apply_font()
        self.bold_font.configure(size=size)
        self.italic_font.configure(size=size)
        self.nothing_font.configure(size=size * _NOTHING_TO_DO_SCALE)
        ttk.Style(self.root).configure("Treeview", rowheight=self._row_height())
        self._fit_radio_indicator()
        self._fit_size_column()
        self._fit_bottom_row()
        if self.overview_panel is not None:
            self.overview_panel._fit_columns(self.overview_panel.rows.values())
        if self.golden_panel is not None:
            self.golden_panel.fit_columns()
        self._fit_marks()
        if self.dat_panel is not None:
            self.dat_panel.fit_columns()
        page = getattr(self.info_panel, "back", None) or self.info_panel
        if page is not None and page.kind == "golden":
            for item, game in page.games.items():
                if page.tree.exists(item):
                    page.tree.item(item, image=page.mark_of(game))
            page.grid.later()
        self._fit_folder_text()

    def _fit_radio_indicator(self) -> None:
        """The circle grows with the font, so that the red dot stays easy to see."""
        size = max(12, round(tkfont.nametofont("TkDefaultFont").metrics("linespace") * 0.8))
        for name in ("TRadiobutton", _DOT_STYLE):
            ttk.Style(self.root).configure(name, indicatorsize=size, indicatormargin=(0, 0, 8, 0))

    def _fit_size_column(self) -> None:
        """Wide enough for files up to 99 GB, also after changing the font size."""
        width = tkfont.nametofont("TkDefaultFont").measure(format_kb(99 * 1024**3) + _CELL_GAP) + 16
        self.tree.column("size", width=width, minwidth=width)

    def _fit_bottom_row(self) -> None:
        """Keeps the filters above the list in sight, also with a large font."""
        self.root.update_idletasks()
        needed = min(self.filter_bar.smallest(), self.root.winfo_screenwidth())
        self.root.minsize(max(_MIN_WIDTH, needed), _MIN_HEIGHT)

    def _use_icon(self) -> None:
        """The program's own icon instead of Tk's feather (Merkliste 117); without the file it stays."""
        folder = Path(__file__).parent
        try:
            if self.root.tk.call("tk", "windowingsystem") == "win32":
                self.root.iconbitmap(default=str(folder / "icon.ico"))  # all sizes, sharp in the taskbar too
            else:
                self._icon = tk.PhotoImage(master=self.root, file=str(folder / "icon.png"))
                self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def bind_zoom(self, widget) -> None:
        """Ctrl with the mouse wheel, + and -, and 0 for the usual size (Merkliste 115), on a widget whose own
        keys or wheel would otherwise act first."""
        widget.bind("<Control-MouseWheel>", self._on_zoom)
        if self.root.tk.call("tk", "windowingsystem") == "x11":  # there the wheel may come as buttons 4 and 5
            widget.bind("<Control-Button-4>", lambda _event: self._zoom(1))
            widget.bind("<Control-Button-5>", lambda _event: self._zoom(-1))
        for key, steps in (("plus", 1), ("equal", 1), ("KP_Add", 1), ("minus", -1), ("KP_Subtract", -1)):
            widget.bind(f"<Control-{key}>", lambda _event, steps=steps: self._zoom(steps))
        for key in ("<Control-Key-0>", "<Control-KP_0>"):
            widget.bind(key, lambda _event: self._zoom(self._usual_font_size() - self.font_size - self._zoom_steps))

    def _zoom(self, steps: int) -> str:
        """Every size lays out the whole window anew: steps that come faster than that are taken together, or the
        window would not answer for seconds (Merkliste 238)."""
        self._zoom_steps += steps
        if not self._zoom_waits:
            self._zoom_waits = True
            self.root.after_idle(self._zoom_now)
        return "break"

    def _zoom_now(self) -> None:
        steps, self._zoom_steps, self._zoom_waits = self._zoom_steps, 0, False
        self.change_font_size(steps)

    def _usual_font_size(self) -> int:
        """The size without a choice of the user. Under Linux Tk often takes a 4K screen for one of 96 dpi and
        everything would be tiny: there it grows with the screen."""
        if self.root.tk.call("tk", "windowingsystem") != "x11" or self.root.winfo_fpixels("1i") > 110:
            return _FONT_SIZE
        factor = self.root.winfo_screenheight() / 1080
        return min(2 * _FONT_SIZE, round(_FONT_SIZE * factor)) if factor > 1.4 else _FONT_SIZE

    def _start_size(self) -> tuple[int, int]:
        """The window grows with the usual font size: twice the letters in the same window cut off buttons and labels
        on a 4K screen under Linux (Merkliste 201). It leaves room for the bars of the desktop."""
        factor = self._usual_font_size() / _FONT_SIZE
        if factor <= 1:
            return 1100, 650
        return (min(round(1100 * factor), self.root.winfo_screenwidth() * 9 // 10),
                min(round(650 * factor), self.root.winfo_screenheight() * 9 // 10))

    def _on_zoom(self, event) -> str:
        return self._zoom(1 if event.delta > 0 else -1)  # "break": otherwise the list scrolls along while zooming

    def _apply_dark_mode(self) -> None:
        self.root.configure(background=_BLACK)
        style = ttk.Style(self.root)
        # The Windows default theme ignores background colors, "clam" applies them.
        style.theme_use("clam")
        style.configure(
            ".", background=_BLACK, foreground=_WHITE, fieldbackground=_BLACK,
            bordercolor=_BLACK, lightcolor=_BLACK, darkcolor=_BLACK,
        )
        style.configure("Treeview", background=_BLACK, foreground=_WHITE, rowheight=self._row_height(), borderwidth=0)
        style.map("Treeview", background=[("selected", _SELECTED)], foreground=[("selected", _WHITE)])
        style.configure("Treeview.Heading", background=_DARK_GRAY, foreground=_WHITE, relief="flat")
        style.map("Treeview.Heading", background=[("active", _GRAY)])
        for part in ("Cell", "Heading"):
            style.configure(f"{_OVERVIEW_STYLE}.{part}", padding=(_CELL_PADDING, 0))
        style.configure("TButton", background=_DARK_GRAY, foreground=_WHITE, bordercolor=_GRAY)
        style.map("TButton", background=[("active", _GRAY)], foreground=[("disabled", _LIGHT_GRAY)])
        style.configure("TCheckbutton", background=_BLACK, foreground=_WHITE, indicatorbackground=_BLACK)
        style.map(
            "TCheckbutton",
            background=[("active", _BLACK)],
            indicatorbackground=[("selected", _SELECTED), ("active", _DARK_GRAY)],
        )
        # A light ring on dark gray, and a red dot for the chosen view: On black, the default is hard to see.
        style.configure(
            "TRadiobutton", background=_BLACK, foreground=_WHITE, indicatorbackground=_DARK_GRAY,
            indicatorforeground=_RED, upperbordercolor=_LINE_COLOR, lowerbordercolor=_LINE_COLOR,
        )
        style.map(
            "TRadiobutton",
            background=[("active", _BLACK)],
            foreground=[("disabled", _LIGHT_GRAY)],
            indicatorbackground=[("active", _GRAY)],
            indicatorforeground=[("disabled", _LIGHT_GRAY)],
        )
        # Switches such as Deep Scan: the circle with the red dot of the views, not a check box.
        style.layout(_DOT_STYLE, style.layout("TRadiobutton"))
        style.configure(_DOT_STYLE, **style.configure("TRadiobutton"))
        style.map(_DOT_STYLE, **style.map("TRadiobutton"))
        self._fit_radio_indicator()
        # The status bar in the color of the station: green, on the golden copy's page yellow, for the devices blue.
        for label, frame, color in ((_HIGHLIGHT_STYLE, _HIGHLIGHT_FRAME_STYLE, _KEEP_TEXT),
                                    (_GOLDEN_STYLE, _GOLDEN_FRAME_STYLE, _CHANGED_TEXT),
                                    (_DEVICES_STYLE, _DEVICES_FRAME_STYLE, _OUTDATED_TEXT)):
            style.configure(label, background=color, foreground="#000000")
            style.configure(frame, background=color)
        for station, name in _PRIMARY.items():
            color = _STATION_COLORS[station]
            style.configure(name, background=color, foreground="#000000", bordercolor=color, lightcolor=color,
                            darkcolor=color, focuscolor="#000000")
            style.map(name, background=[("disabled", _DARK_GRAY), ("active", _WHITE)],
                      foreground=[("disabled", _LIGHT_GRAY)])
        style.configure("Filter.TButton", padding=(8, 2))  # flatter than the buttons that do something
        style.configure("Devices.Filter.TButton", foreground=_OUTDATED_TEXT, bordercolor=_OUTDATED_TEXT, padding=(8, 2))
        style.configure("Set.Filter.TButton", foreground=_CHANGED_TEXT, bordercolor=_CHANGED_TEXT,
                        lightcolor=_CHANGED_TEXT, darkcolor=_CHANGED_TEXT)
        style.configure(
            "TEntry", fieldbackground=_DARK_GRAY, foreground=_WHITE, insertcolor=_WHITE,
            bordercolor=_GRAY, selectbackground=_SELECTED, selectforeground=_WHITE,
        )
        style.configure(
            "TCombobox", fieldbackground=_DARK_GRAY, background=_DARK_GRAY, foreground=_WHITE,
            arrowcolor=_WHITE, bordercolor=_GRAY,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", _DARK_GRAY)], foreground=[("readonly", _WHITE)],
            selectbackground=[("readonly", _DARK_GRAY)], selectforeground=[("readonly", _WHITE)],
        )
        # The open list of a combobox is a plain Tk listbox; it only takes colors from the option database.
        for option, color in (("background", _DARK_GRAY), ("foreground", _WHITE),
                              ("selectBackground", _SELECTED), ("selectForeground", _WHITE)):
            self.root.option_add(f"*TCombobox*Listbox.{option}", color)
        style.configure("Horizontal.TProgressbar", background=_GREEN, troughcolor=_DARK_GRAY, bordercolor=_GRAY, thickness=24)
        for name, color in ((_GOLDEN_BAR_STYLE, _CHANGED_TEXT), (_DEVICES_BAR_STYLE, _OUTDATED_TEXT)):
            style.configure(name, background=color, troughcolor=_DARK_GRAY, bordercolor=_GRAY, thickness=24)
        for bar in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            style.configure(bar, background=_GRAY, troughcolor=_BLACK, arrowcolor=_WHITE, bordercolor=_BLACK,
                            gripcount=0, gripsize=0)  # no lines that cut its grip in two (Tk 8.6, Tk 9; Merkliste 232)
            style.map(bar, background=[("active", _LIGHT_GRAY)])

    def _leave_room_for_taskbar(self, event=None) -> None:
        if event is not None and event.widget is not self.root:
            return
        room = 0
        try:
            zoomed = self.root.state() == "zoomed"
        except tk.TclError:
            return
        if zoomed:
            top = _hidden_taskbar_top()
            if top is not None:
                room = max(0, self.root.winfo_rooty() + self.root.winfo_height() - top)
        if room != self._taskbar_room:
            self._taskbar_room = room
            self.status_row.configure(padding=(0, 0, 0, room))

    def _use_dark_title_bar(self, toplevel=None) -> None:
        """Switches the Windows title bar to dark; if it stays light, no harm is done."""
        toplevel = toplevel or self.root
        try:
            toplevel.update_idletasks()
            handle = ctypes.windll.user32.GetParent(toplevel.winfo_id())
            enabled = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, 20, ctypes.byref(enabled), ctypes.sizeof(enabled))
        except (AttributeError, OSError):
            pass

    def _build_widgets(self) -> None:
        self._apply_font()
        self._apply_dark_mode()
        self.bold_font = tkfont.nametofont("TkDefaultFont").copy()
        self.bold_font.configure(weight="bold")
        self.italic_font = tkfont.nametofont("TkDefaultFont").copy()  # grows with the others (Merkliste 288)
        self.italic_font.configure(slant="italic")

        self.way = _WayBar(self)
        self.way.pack(fill="x")

        # One field on every page, always on /; its hint stands in it while it is empty.
        search_row = self.search_row = ttk.Frame(self.root, padding=(8, 8, 8, 0))
        search_row.pack(fill="x")
        self.search_entry = ttk.Entry(search_row, textvariable=self.search, width=_FILTER_MIN_CHARS)
        self.search_entry.pack(fill="x", ipady=4)
        self.search_hint = tk.Label(self.search_entry, background=_DARK_GRAY, foreground=_LINE_COLOR, anchor="w",
                                    font="TkDefaultFont", cursor="xterm")
        self.search_key = tk.Label(self.search_entry, background=_DARK_GRAY, foreground=_LINE_COLOR, text="/",
                                   font="TkDefaultFont", padx=8)
        self.search_key.place(relx=1.0, rely=0.5, x=-4, anchor="e")
        for label in (self.search_hint, self.search_key):
            label.bind("<Button-1>", lambda _event: self.focus_search())
        self.filter_bar = _FilterBar(self)
        self.filter_bar.pack(fill="x")

        # The page of a platform: where one is, and what can be done there. The other pages bring their own.
        info_row = self.info_row = ttk.Frame(self.root, padding=(16, 8, 16, 8))
        info_row.pack(fill="x")
        info_row.columnconfigure(1, weight=1)
        platform_part = self.platform_part = ttk.Frame(info_row)
        platform_part.grid(row=0, column=0, sticky="w")
        self.platform_label = ttk.Label(platform_part, text=tr("overview.title") + " ›", foreground=_KEEP_TEXT,
                                        font=self.bold_font, cursor="hand2")
        self.platform_label.bind("<Button-1>", lambda _event: self.go_station(workbench_way.COLLECTION))
        self.info_label = ttk.Label(platform_part, textvariable=self.info, font=self.bold_font)
        self.info_label.pack(side="left")
        self.shown_count = tk.StringVar(self.root)  # "312 of 1,706 games"
        ttk.Label(platform_part, textvariable=self.shown_count, foreground=_LINE_COLOR).pack(side="left", padx=(16, 0))
        list_row = self.list_row = _FlowRow(info_row)
        list_row.grid(row=0, column=1, sticky="ew")
        self.keep_button = ttk.Button(list_row, text=_with_key(tr("keys.short.keep"), "k"), command=self.promote_selected)
        self.discard_button = ttk.Button(list_row, text=_with_key(tr("keys.short.delete"), "x"),
                                         command=self.demote_selected)
        self.more_button = _MoreButton(list_row, self.more_entries)
        self.swap_button = ttk.Button(list_row, text=_with_key(tr("swap.button"), "t"),
                                      style=_PRIMARY[workbench_way.COLLECTION], command=self.swap_selected)
        for button in (self.keep_button, self.discard_button, self.more_button, self.swap_button):
            list_row.add(button)
        # What the platform's gamelist.xml and the media search brought: a gray line of its own below.
        self.gamelist_info = tk.StringVar(self.root)
        self.gamelist_label = ttk.Label(info_row, textvariable=self.gamelist_info, foreground=_LINE_COLOR)

        # The status, and on the right the folder, in the color of the station.
        self.status_row = ttk.Frame(self.root, style=_HIGHLIGHT_FRAME_STYLE)
        self.status_row.pack(side="bottom", fill="x")
        self._taskbar_room = 0
        # Maximized under a taskbar that hides itself: room below the status, or the taskbar covers it.
        self.root.bind("<Configure>", self._leave_room_for_taskbar, add="+")
        self.folder_label = ttk.Label(self.status_row, style=_HIGHLIGHT_STYLE, padding=8)
        self.folder_label.pack(side="right", anchor="n")
        for text in (self.folder, self.status):
            text.trace_add("write", lambda *_args: self._fit_folder_text())
        self.status_row.bind("<Configure>", lambda _event: self._fit_folder_text())
        self.status_label = ttk.Label(self.status_row, textvariable=self.status, style=_HIGHLIGHT_STYLE, padding=8)
        self.status_label.pack(side="left", fill="x", expand=True)
        self.status_label.bind("<Configure>", lambda event: self.status_label.configure(wraplength=event.width - 16))
        self.status_label.bind("<Configure>", lambda _event: self._fit_bar(), add="+")
        # The few keys of the page in a line above the status; what does not fit is left out, F1 stays.
        self.short_keys = ttk.Frame(self.root, padding=(16, 8, 16, 8))
        self.short_keys.pack(side="bottom", fill="x")
        self.short_keys.bind("<Configure>", lambda _event: self._fit_short_keys())
        self._short_keys_shown = None
        self._bind_search_entry()
        # Everything that acts on the file list; locked while the settings take its place.
        self._list_controls = [self.keep_button, self.discard_button, self.swap_button, self.filter_bar.compact]

        middle = self.middle = ttk.Frame(self.root)
        middle.pack(fill="both", expand=True)
        # The list and its scrollbar, hidden together while the settings are open.
        self.list_frame = ttk.Frame(middle)
        self.list_frame.pack(fill="both", expand=True)
        # "hint" stays the first value of every row; only the display puts the size before it.
        # "title" (the name from the gamelist.xml) is shown only where a platform has information.
        self.tree = ttk.Treeview(
            self.list_frame, columns=("hint", "size", "genre", "rating", "players", "year"),
            displaycolumns=("size", "hint"),
            selectmode="extended",
        )
        self.tree.heading("#0", text=tr("window.column.file"), anchor="w")
        self.tree.heading("size", text=tr("window.column.size") + _CELL_GAP, anchor="e")
        self.tree.heading("hint", text=tr("window.column.note"), anchor="w")
        # A click on "Genre" sorts the games by genre, a second one (or a click on "File") by name again.
        self.tree.heading("genre", text=tr("window.column.genre"), anchor="w", command=self.toggle_genre_sort)
        self.tree.heading("#0", command=lambda: self.sort_list("name"))
        self.tree.column("genre", width=200, stretch=False)
        # Rating, players and year of a game, right-aligned so that they stand one below the other.
        for column in ("rating", "players", "year"):  # a click sorts by it, a second one by name again
            self.tree.heading(column, text=tr(f"window.column.{column}") + _CELL_GAP, anchor="e",
                              command=lambda column=column: self.toggle_sort(column))
            self.tree.column(column, width=80, anchor="e", stretch=False)
        self.tree.column("#0", width=560, stretch=True)
        self.tree.column("size", anchor="e", stretch=False)
        self.tree.column("hint", width=500, stretch=True)
        self._fit_size_column()
        scrollbar = ttk.Scrollbar(self.list_frame, orient="vertical", command=self.tree.yview)
        # Only there while the notes do not fit (Merkliste 203); Shift and the mouse wheel scroll too.
        self.note_scrollbar = ttk.Scrollbar(self.list_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scrollbar.set, xscrollcommand=self._note_scrolled)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self._wanted_widths = (0, 0)  # what the longest file name and the longest note need
        self._set_widths = None
        self.tree.bind("<Configure>", lambda _event: self._fit_list_columns(), add="+")

        self.nothing_font = self.bold_font.copy()
        self.nothing_font.configure(size=self.font_size * _NOTHING_TO_DO_SCALE)
        self.nothing_label = ttk.Label(middle, text=tr("window.nothing_to_do"), font=self.nothing_font)
        # All long work shows its progress at the bottom, in the green row (Merkliste 137).
        self.bottom_progress = ttk.Progressbar(self.root, orient="horizontal", mode="determinate")
        # _wait_for: takes the keyboard and the mouse while a short job runs; it has no bindings at all.
        self._shield = tk.Frame(self.root, width=1, height=1, background=_BLACK)
        self._shield.bindtags((str(self._shield),))
        self._shield.place(x=0, y=0, width=1, height=1)
        # Tags created earlier take precedence: A moved file stays brown even inside a stripe.
        self.tree.tag_configure("moved", background=_MOVED)
        self.tree.tag_configure("striped", background=_DARK_GRAY)
        self.tree.tag_configure("game", font=self.bold_font)
        self.tree.tag_configure("problem", font=self.bold_font)
        self.tree.tag_configure("keep", font=self.bold_font, foreground=_KEEP_TEXT)
        self.tree.tag_configure("marked", foreground=_MARKED_TEXT)
        self.tree.tag_configure("separator", foreground=_LINE_COLOR)

        # On the window instead of the list, so that the keys also work after clicking a button.
        # The keys of the terminal version (2026-11-23): x delete, k keep, Enter execute, s settings,
        # f folder, r analyze again, c credits, / search, 1-3 states, l filters, q quit; D, P and the Ctrl keys are gone.
        # Fields where text is typed leave the window's bindtag out, so a letter typed there stays text.
        keys = {
            "x": self.demote_selected, "k": self.promote_selected, "s": self.toggle_settings,
            "f": self.choose_directory, "r": self.reanalyze, "c": self.show_credits, "q": self._quit_key,
            "a": self._scan_all_key, "d": self._deep_scan_key, "h": self._hide_empty_key,
            "n": self._no_games_key, "g": self._g_key, "o": self._open_golden_folder, "p": self._p_key,
            "e": self._edit_key, "z": self.toggle_compact,
            "j": self._merge_key, "t": self._system_key, "v": self._normalize_key,
            "b": self._export_key, "l": self.open_filters,
        }
        waiting = set("adhnjitvbrs")  # the overview's keys: they wait for work in the background, with a note
        for key, action in keys.items():
            for variant in (key, key.upper()):
                self.root.bind(f"<KeyPress-{variant}>", lambda _event, action=action, key=key: None
                               if key in waiting and self._overview_key_waits() else action())
        for key, state in (("1", workbench_filter.MARKED), ("2", workbench_filter.REMOVED), ("3", None)):
            self.root.bind(f"<KeyPress-{key}>", lambda _event, state=state: self._choose_state(state))
        # Enter: the game view (2026-11-25, formerly i); the cleanup is on F12.
        self.root.bind("<Return>", lambda _event: self._enter_key())
        self.root.bind("<KP_Enter>", lambda _event: self._enter_key())
        self.root.bind("<F12>", lambda _event: None if self._overview_key_waits() else self.confirm_delete())
        for key in ("<plus>", "<KP_Add>", "<Insert>"):  # on the golden copy's page: a new profile
            self.root.bind(key, lambda _event: self.new_profile())
        self.root.bind("<Delete>", lambda _event: self.delete_profile())
        self.root.bind("<F2>", lambda _event: None if self._overview_key_waits() else self._rename_key())
        self.root.bind("<numbersign>", lambda _event: self.info_panel.number() if self._golden_games_page() else None)
        self.root.bind("<slash>", lambda _event: self.focus_search())
        self.root.bind("<KP_Divide>", lambda _event: self.focus_search())
        self.root.bind("<F5>", lambda _event: self.reanalyze())
        self.root.bind("<F1>", lambda _event: self.toggle_keys())
        self.root.bind("<question>", lambda _event: self.toggle_keys())
        # As in the terminal version, Ctrl+E only closes the settings.
        self.root.bind("<Control-e>", lambda _event: self._close_settings_key())
        self.root.bind("<Control-E>", lambda _event: self._close_settings_key())
        # "break" prevents Tab from passing the focus to the next button as usual.
        self.root.bind("<Tab>", lambda _event: self._move_game(1))
        self.root.bind("<Shift-Tab>", lambda _event: self._move_game(-1))
        # With the settings open, Esc only returns to the list.
        self.root.bind("<Escape>", lambda _event: self._on_escape())
        # The list needs its own binding, because its default binding would otherwise scroll first.
        self.bind_zoom(self.root)
        self.bind_zoom(self.tree)
        # The list's default keys would stop on the dividing lines and do not know Shift.
        self.tree.bind("<Up>", lambda _event: self._move_cursor(-1, False))
        self.tree.bind("<Down>", lambda _event: self._move_cursor(1, False))
        self.tree.bind("<Shift-Up>", lambda _event: self._move_cursor(-1, True))
        self.tree.bind("<Shift-Down>", lambda _event: self._move_cursor(1, True))
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._drop_separators_from_selection())
        self.tree.bind("<Double-Button-1>", self._file_double_clicked)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Destroy>", self._let_go, add="+")

    def _let_go(self, event) -> None:
        """The window is gone: another program may open the game repository."""
        if event.widget is self.root:
            import workbench_lock

            workbench_lock.release()

    def _bind_search_entry(self) -> None:
        # Without the window's bindtag, typing an "x" or "k" here cannot change a deletion mark.
        entry = self.search_entry
        entry.bindtags((str(entry), entry.winfo_class(), "all"))
        for text in (self.search, self.platform_search, self.golden_search, self.games_search, self.devices_search):
            text.trace_add("write", lambda *_args: self._search_changed())
            text.trace_add("write", lambda *_args: self._show_search_hint())
        entry.bind("<FocusIn>", lambda _event: self._show_search_hint(True))
        entry.bind("<FocusOut>", lambda _event: self._show_search_hint(False))
        entry.bind("<Return>", lambda _event: self.leave_search())
        entry.bind("<Tab>", lambda _event: self.leave_search())
        entry.bind("<Shift-Tab>", lambda _event: self.leave_search())
        entry.bind("<Down>", lambda _event: self.leave_search())
        entry.bind("<Escape>", lambda _event: self.leave_search(clear=True))
        self.bind_zoom(entry)

    def _choose_state(self, state: str | None) -> None:
        """1, 2 and 3 set the state filter of a platform's list: discarded alternatives, not included, all."""
        if not self._list_locked() and self.filters["list"].state != state:
            self.set_filter(workbench_filter.STATE, state)

    # The filters ------------------------------------------------------------------------------

    def set_filter(self, kind: str, value) -> None:
        """A choice in a filter's menu (None: all); on a platform's list "platform" goes to another one."""
        place = self._filter_place()
        if place is None or self._golden_busy():
            return
        if kind == workbench_filter.PLATFORM and place in ("list", "games"):
            self.jump_to(value)
            return
        self.filters[place].set(kind, value)
        self.leave_search()

    def clear_filters(self) -> None:
        place = self._filter_place()
        if place is not None and not self._golden_busy():
            self.filters[place].clear()
            self.leave_search()

    def filter_choices(self, kind: str) -> list[tuple]:
        """(value, text) of a filter's menu on this page."""
        place = self._filter_place()
        if place == "overview":
            panel = self.overview_panel
            facts = panel.games.facts() if kind in (workbench_filter.GENRE, workbench_filter.YEAR) else ()
            rows = panel.rows.values()
            platforms = workbench_search.makers(row for row in rows if not row.merged_into and not row.parent)
        elif place == "golden":
            rows = self.golden_panel.rows.values()
            facts, platforms = workbench_search.golden_facts(rows), workbench_search.makers(rows)
        elif place in ("games", "device"):
            from workbench_games_page import facts_of

            games = self.info_panel.games.values()
            facts, platforms = [facts_of(game) for game in games], ()
            if place == "device":
                platforms = sorted({game.folder for game in games}, key=str.casefold)
        else:
            facts, platforms = self.list_filter.facts(), ()
        return workbench_filter.choices(kind, place or "list", facts, platforms)

    def other_platforms(self) -> list[tuple[str, list]]:
        """For the platform filter of a list: the scanned platforms with games by manufacturer; empty where the
        folder was opened without its overview. On a golden copy's page its folders."""
        if self._filter_place() == "games":
            from workbench_platforms import group_rows

            rows = self.golden_panel.rows.values() if self.golden_panel is not None else ()
            return group_rows([row for row in rows if row.games], by_year=True)
        if self._overview_rows is None or self._overview_rows[0] != self.collection_root:
            return []
        return workbench_search.other_platforms(self._overview_rows[1])

    def jump_to(self, folder: str) -> None:
        """Another platform's list without the way through the overview; from a golden copy's page the games of
        another of its folders."""
        from workbench_db import folder_path, refresh_rows

        if self._filter_place() == "games":
            row = self.golden_panel.rows[folder]
            if row.platform != self.info_panel.platform:
                self.close_info()
                self.golden_panel._highlight(folder)
                self.open_golden_view(row.platform, row.state)
            return
        left, root = self.directory, self.collection_root
        if left is None or left == folder_path(root, folder):
            return
        config = self.config_loader()
        rows = self._overview_rows[1]  # what k and x changed on the platform left behind
        self._overview_rows = (root, self._wait_for(lambda: refresh_rows(root, config, rows, left)))
        self.open_platform(folder)

    def open_filters(self) -> None:
        """l: all filters in one menu."""
        if self._filter_place() not in (None, "devices") and not self._golden_busy() and self._busy is None:
            self.filter_bar.open_all()

    def _quit_key(self) -> None:
        """q goes one step back like Esc, but not while the settings, the folder choice or a question is open."""
        if self.dat_panel is not None:
            self.close_dat()
            return
        if self.edit_panel is not None or (self._golden_busy() and not self._questions):
            return  # q in the form is a letter; outside the fields it does not throw the form away
        if self.info_panel is not None and not self._questions:
            self.leave_info()
        elif not self._list_locked() or self._overview_keys_work():
            self._on_escape()

    def _overview_keys_work(self) -> bool:
        """The overview is shown, nothing lies on top of it, and no merge, enrichment or cleanup is running."""
        return (self.overview_panel is not None and self.settings_panel is None and self.folder_panel is None
                and self.keys_panel is None and self.info_panel is None and self.golden_panel is None
                and self.dat_panel is None and not self._questions and self._busy is None)

    def _g_key(self) -> None:
        """g: the golden copy, also from a platform and its games (Merkliste 259); in the golden copy one step back."""
        if self.edit_panel is not None or self._golden_busy():
            return  # the form of a game: Esc or Cancel leave it
        if self.info_panel is not None and self.info_panel.kind in ("golden", "golden_game"):
            self.leave_info()  # back to the games, or to the golden copy's rows
        elif self.golden_panel is not None and self.golden_panel.devices:
            if self._golden_page_free():
                self.show_devices(False)
        elif self.golden_panel is not None:
            self.close_golden()
        elif self._overview_keys_work():
            self.open_golden()
        elif self.review is not None and self.keys_panel is None \
                and (self.info_panel is not None or not self._list_locked()):
            self.go_station(workbench_way.GOLDEN)

    def _view_golden(self) -> None:
        """The button "Golden copy (g)" in the overview: as g."""
        if self.golden_panel is None and self._overview_keys_work():
            self.open_golden()

    def open_golden(self) -> None:
        """The golden copy in place of the overview: one row per folder, with where it came from, its game files,
        size, media, gamelist.xml and state."""
        from workbench_golden import golden_folder, golden_overview

        panel = self.overview_panel
        states = {folder: row.golden for folder, row in panel.rows.items() if getattr(row, "golden", None)}
        root = self.collection_root
        rows = self._wait_for(lambda: golden_overview(root, states))
        self.golden_search.set("")  # the page opens with everything it has
        self.filters["golden"].clear()
        golden = self.golden_panel = GoldenPanel(self, rows, golden_folder(root))
        panel.frame.pack_forget()  # comes back when the golden copy closes
        golden.frame.pack(fill="both", expand=True)
        self._golden_bars(True)
        self._overview_status = self.status.get()
        self.status.set(tr("golden.overview.status", folders=_count(len(rows)),
                           files=_count(sum(row.games for row in rows))) if rows else tr("golden.overview.empty"))
        self._refresh_locks()
        golden.tree.focus_set()

    def open_dat(self, check: bool = False) -> None:
        """No-Intro's lists in place of the overview (P1); check: asks at once whether to check the files."""
        from workbench_dat import platform_counts

        if not self._overview_keys_work() or self._batch is not None:
            return
        root = self.collection_root
        rows = self._wait_with_banner(tr("overview.loading"), lambda: platform_counts(root))
        panel = self.dat_panel = DatPanel(self, rows)
        self.overview_panel.frame.pack_forget()  # comes back when the page closes
        panel.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        self._grow_to_fit()
        panel.tree.focus_set()
        if check:
            panel.check()

    def close_dat(self) -> None:
        panel = self.dat_panel
        if panel is None or panel.stop is not None or self._questions or self._waiting:
            return
        if panel.choosing is not None:
            panel.choosing.close()
            return
        self.dat_panel = None
        panel.frame.destroy()
        self.overview_panel.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        self._fit_bottom_row()
        if panel.changed:  # other files may stay now: the numbers and the golden copy's state anew
            chosen = self.overview_panel.tree.selection()
            self.show_overview()
            tree = self.overview_panel.tree
            if chosen and tree.exists(chosen[0]):
                tree.selection_set(chosen[0])
                tree.focus(chosen[0])
                tree.see(chosen[0])
        self.overview_panel.tree.focus_set()

    def _golden_bars(self, golden: bool) -> None:
        """The status bar in the color of the station: yellow on the golden copy's page, blue for the devices, green
        elsewhere."""
        if not golden:
            label, frame, bar = _HIGHLIGHT_STYLE, _HIGHLIGHT_FRAME_STYLE, "Horizontal.TProgressbar"
        elif self.golden_panel is not None and self.golden_panel.devices:
            label, frame, bar = _DEVICES_STYLE, _DEVICES_FRAME_STYLE, _DEVICES_BAR_STYLE
        else:
            label, frame, bar = _GOLDEN_STYLE, _GOLDEN_FRAME_STYLE, _GOLDEN_BAR_STYLE
        self.status_row.configure(style=frame)
        for widget in (self.folder_label, self.status_label):
            widget.configure(style=label)
        self.bottom_progress.configure(style=bar)  # (Merkliste 39)

    # The way: Collection, Golden Copy, Devices -------------------------------------------------

    def station(self) -> str:
        if self.golden_panel is None:
            return workbench_way.COLLECTION
        return workbench_way.DEVICES if self.golden_panel.devices else workbench_way.GOLDEN

    def _way_open(self) -> bool:
        """Whether a click may lead away: not from a form or a question, and not while something runs."""
        return (self.collection_root is not None and self._busy is None and self._batch is None and not self._waiting
                and not self._questions and self.settings_panel is None and self.folder_panel is None
                and self.edit_panel is None and self.profile_form is None and self._analysis is None)

    def _refresh_way(self) -> None:
        rows = None
        if self.overview_panel is not None:
            rows = self.overview_panel.rows.values()
        elif self._overview_rows is not None and self._overview_rows[0] == self.collection_root:
            rows = self._overview_rows[1]
        self.way.show(self.station(), workbench_way.details(rows, self._way_facts, self.device_watch().outdated()
                                                            if self.collection_root is not None else 0), self._way_open())

    def go_station(self, station: str) -> None:
        """A click on a station: whatever lies on top closes, then its page opens."""
        if not self._way_open():
            return
        self.close_keys()
        self.close_dat()  # the choice of a file, if it is open
        self.close_dat()
        while self.info_panel is not None:
            self.close_info()
        if station == workbench_way.COLLECTION:
            if self.golden_panel is not None:
                self.close_golden()
            elif self.overview_panel is None:
                self.back_to_overview()
            return
        if self.overview_panel is None:
            self.back_to_overview()
        if self.golden_panel is None:
            self._view_golden()
        self.show_devices(station == workbench_way.DEVICES)

    def show_devices(self, devices: bool) -> None:
        """The page Devices in place of the golden copy's, or the other way round."""
        from workbench_profiles import load_profiles

        panel = self.golden_panel
        if panel is None or panel.devices == devices:
            return
        rows = list(panel.rows.values())
        self.devices_search.set("")
        self.golden_search.set("")
        self.filters["golden"].clear()
        self.status.set("")
        panel.frame.destroy()
        if devices:
            self.golden_panel = DevicesPanel(self, rows, panel.golden, load_profiles(self.collection_root))
            self.golden_panel.show()  # its status line needs the page in place
        else:
            self.golden_panel = GoldenPanel(self, rows, panel.golden)
        self.golden_panel.frame.pack(fill="both", expand=True)
        self._way_facts = workbench_way.way_facts(self.collection_root)
        self._golden_bars(True)
        self._refresh_locks()
        self.golden_panel.tree.focus_set()

    def device_watch(self):
        """What is known about the devices of this collection; it stays while other pages are shown."""
        from workbench_devices import Watch

        if self._watch is None or self._watch.root != self.collection_root:
            if self._watch is not None:
                self._watch.cancel()
            self._watch = Watch(self.collection_root)
        return self._watch

    def common_entries(self) -> list:
        """What stands at the end of More on several pages."""
        quiet = self._busy is None and self._batch is None
        entries = [None, (tr("window.button.folder"), "f", self.choose_directory, quiet)] \
            if self.collection_root is None or self.overview_panel is not None else [None]
        if self.config_file is not None:
            entries.append((tr("window.button.settings"), "s", self.toggle_settings, quiet))
        return [*entries, (tr("keys.short.all"), "F1", self.toggle_keys, True)]

    def more_entries(self) -> list:
        """More on the page of a platform."""
        there = self.review is not None and not self._list_locked()
        return [(tr("keys.short.cleanup_all"), "F12", self.confirm_delete, there and self._busy is None), None,
                (tr("keys.short.game_info"), "Enter", self._enter_key, there),
                (tr("way.report"), "", self.toggle_report, there and self._in_collection()),
                (tr("window.button.reanalyze"), "r", self.reanalyze, there), *self.common_entries()]

    def _refresh_frame(self) -> None:
        """What belongs to a platform's files alone is only there with them: the row above them and the views."""
        on_list = (self.settings_panel is None and self.folder_panel is None and self.overview_panel is None
                   and self.keys_panel is None and self.info_panel is None and self.edit_panel is None)
        if on_list and not self.info_row.winfo_manager():
            self.info_row.pack(fill="x", before=self.middle)
        elif not on_list:
            self.info_row.pack_forget()
        self._show_short_keys()
        self._refresh_way()

    def _fit_folder_text(self) -> None:
        """The folder at the right of the status row; a long one loses its beginning, not the status its room."""
        font = tkfont.nametofont("TkDefaultFont")
        text = self.folder.get()
        room = max(self.status_row.winfo_width() - font.measure(self.status.get()) - 48
                   - (self._BAR_ROOM + 28 if self._bar_on else 0), 0 if self._bar_on else 120)
        if font.measure(text) > room and (self.directory is None or room < 120):
            text = ""  # "no folder chosen yet" is no path: its end alone says nothing (Merkliste 211)
        while len(text) > 4 and font.measure(text) > room:
            text = "…" + text[2:]
        if self.folder_label.cget("text") != text:
            self.folder_label.configure(text=text)
        self._fit_bar()

    def _p_key(self) -> None:
        """p: the next device; on the golden copy's page to the devices."""
        self.show_in_list()  # in the view of a game found, p means this
        if not self._golden_page_free():
            return
        if self.golden_panel.devices:
            self.golden_panel.step()
        else:
            self.show_devices(True)

    def _golden_page_free(self) -> bool:
        return (self.golden_panel is not None and self.info_panel is None and self.profile_form is None
                and not self._questions and self._busy is None)

    def new_profile(self) -> None:
        if self._golden_page_free():
            self.show_devices(True)
            self._open_profile_form(None)

    def edit_profile(self) -> None:
        if not self._golden_page_free():
            return
        self.show_devices(True)
        if self.golden_panel.profile is None:
            self.status.set(tr("profile.none_chosen"))
            return
        self._open_profile_form(self.golden_panel.profile)

    def _open_profile_form(self, profile) -> None:
        panel = self.golden_panel
        form = self.profile_form = ProfileForm(self, profile, list(panel.rows))
        panel.frame.pack_forget()
        form.frame.pack(fill="both", expand=True)
        self._refresh_locks()

    def leave_profile_form(self) -> None:
        """Cancel and Esc in the profile's form: with changes not saved a question first (Merkliste 151)."""
        form = self.profile_form
        if form is None or self._questions:
            return
        if form.choosing is None and form.state() != form.saved:
            answer = self.ask("question", tr("profile.unsaved_title"), tr("profile.unsaved"),
                              (("profile.save", "save"), ("profile.discard", "discard"),
                               ("profile.keep_editing", None)), "save")
            if self.profile_form is not form:
                return
            if answer == "save":
                self.save_profile()
                return
            if answer is None:
                return
        self.close_profile_form()

    def close_profile_form(self) -> None:
        if self.profile_form is None:
            return
        if self.profile_form.choosing is not None:  # its folder choice goes with it
            self.profile_form.choosing.frame.destroy()
        self.profile_form.frame.destroy()
        self.profile_form = None
        if self.golden_panel is not None:
            self.golden_panel.frame.pack(fill="both", expand=True)
            self.golden_panel.tree.focus_set()
        self._refresh_locks()

    def save_profile(self) -> None:
        """Save in the profile's form: stored, and the page shows what goes along."""
        from workbench_profiles import load_profiles, save_profile

        form = self.profile_form
        if form is None:
            return
        try:
            profile = form.profile()
            save_profile(self.collection_root, profile, old_name=form.old_name)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("profile.label").rstrip(": "), str(error), parent=self.root)
            return
        self.close_profile_form()
        panel = self.golden_panel
        self.devices_search.set("")
        panel.set_profiles(load_profiles(self.collection_root), profile.name)
        self._way_facts = ((self._way_facts or (1, 0))[0], len(panel.profiles),
                           workbench_way.waiting(self._way_facts))
        panel.check(profile.name)
        self._refresh_way()  # the number of profiles on top (Merkliste 245)
        self.status.set(tr("profile.saved", name=profile.name))

    def delete_profile(self) -> None:
        from workbench_profiles import delete_profile, load_profiles

        if not self._golden_page_free():
            return
        panel = self.golden_panel
        if not panel.devices:
            return
        if panel.profile is None:
            self.status.set(tr("profile.none_chosen"))
            return
        name = panel.profile.name
        if not messagebox.askyesno(tr("profile.delete"), tr("profile.delete_question", name=name), default="no",
                                   parent=self.root):
            return
        delete_profile(self.collection_root, name)
        panel.set_profiles(load_profiles(self.collection_root))
        self._way_facts = ((self._way_facts or (1, 0))[0], len(panel.profiles),
                           workbench_way.waiting(self._way_facts))
        panel.check("")
        self._refresh_way()
        self.status.set(tr("profile.deleted", name=name))

    def export_profile(self) -> None:
        """b: the golden copy to the device chosen; on the golden copy's page it leads to the devices, and without
        one to the form that makes it (Merkliste 217)."""
        from workbench_devices import place_text
        from workbench_golden import golden_built, golden_folder

        if not self._golden_page_free():
            return
        if not golden_built(self.collection_root):
            self.status.set(tr("export.no_golden", golden=golden_folder(self.collection_root)))
            return
        if not self.golden_panel.devices or not self.golden_panel.profiles:
            self.show_devices(True)
            if not self.golden_panel.profiles:
                self.new_profile()
            return
        profile, device = self.golden_panel.profile, self.golden_panel.device
        if profile is None:
            return
        if device is not None and device.online is False:
            self.status.set(tr("devices.offline_export", name=profile.name, place=place_text(device)))
            return
        self.export_to(profile.backend, profile=profile)

    def open_screenscraper(self, note: str | None = None) -> bool:
        """ScreenScraper... in the settings, and before the first run; True if it was saved."""
        if self._questions:
            return False
        saved = self._on_top(ScreenScraperPanel(self, note))
        if self.golden_panel is not None:
            self.golden_panel.tree.focus_set()
        elif not self._questions:
            self._focus_after_question()
        return saved

    def _on_top(self, panel) -> bool:
        """Shows a form on top of the page like a question, until its answer is set; True for 1."""
        self._questions.append((panel.frame, panel.answer, [None, True], 0))
        panel.frame.place(in_=self.middle, relx=0, rely=0, relwidth=1, relheight=1)
        panel.frame.lift()
        self._refresh_locks()
        panel.first.focus_set()
        try:
            self.root.wait_variable(panel.answer)
            saved = panel.answer.get() == 1
        except tk.TclError:  # the window was destroyed meanwhile
            return False
        self._questions.pop()
        panel.frame.destroy()
        self._refresh_locks()
        return saved

    def _screenscraper_logins(self, refused: str | None = None):
        """(the program's login, the user's); asks for the account if there is none, or with refused (what
        ScreenScraper said about the one stored, Merkliste 246). None: it cannot be asked."""
        from workbench_scrape_run import developer_login, load_account

        developer = developer_login()
        if developer is None:
            self.ask("info", "ScreenScraper", tr("scrape.no_access"), (("dialog.ok", True),), True)
            return None
        account = load_account(self.settings_path)
        if account is None or refused:
            saved = self.open_screenscraper(refused or tr("scrape.no_account"))
            account = load_account(self.settings_path) if saved else None
        return (developer, account) if account is not None else None

    def search_game(self) -> None:
        """Search ScreenScraper... in a game's view: the user picks the game there, and its gaps are filled."""
        from workbench_db import Collection, info_of, load_game_info
        from workbench_scrape_run import languages_of, load_choice, one_game, shown_name
        from workbench_screenscraper import Client

        view = self.info_panel
        if view is None or view.kind not in ("game", "golden_game") or self._questions or self._busy or self._waiting:
            return
        root, title, okay = self.collection_root, "ScreenScraper", (("dialog.ok", True),)
        if view.kind == "golden_game":
            folder, rom = view.game.source_folder, view.game.source_rom
        else:
            _result, entry = self._highlighted()
            if (info_of(self._game_info, entry.path) or {}).get("kind") == "no_game":
                self.status.set(tr("game.no_game"))
                return
            with Collection(root) as collection:
                folder, rom = collection.place_of(self.directory, entry.path)
        logins = self._screenscraper_logins()
        if logins is None:
            return
        wanted, language = load_choice(self.settings_path)
        try:
            config = self.config_loader()
            one = one_game(root, folder, rom, wanted, languages_of(language), config)
        except (OSError, ValueError) as error:
            self.ask("error", title, str(error), okay, True)
            return
        if one.system is None:
            self.ask("info", title, tr("scrape.no_system", names=_shown_key(folder)), okay, True)
            return
        if not one.gaps:
            self.ask("info", title, tr("scrape.search.complete"), okay, True)
            return
        stop = threading.Event()
        panel = ScreenScraperSearch(self, Client(*logins, stop=stop), one, stop)
        self.root.after_idle(panel.search)
        if not self._on_top(panel):
            if panel.refused and self._screenscraper_logins(panel.refused) is not None:
                self.search_game()  # with the account as it is now
                return
            view.text.focus_set()
            return
        gift = panel.gift
        if view.kind == "golden_game":  # its gamelist.xml gets it at the next F12, the page shows it at once, as with e
            from workbench_golden import take_gift

            take_gift(view.game, gift)
            page = view.back
            view.frame.destroy()
            self.info_panel = page
            page.show()
            self.open_golden_game(view.game)
            self._refresh_golden_states(config, {folder})
        else:
            self._game_info = load_game_info(self.directory)
            self.close_info()
            self._show_name_column()
            self._show_all_groups()
            self.open_info("game")
        names = [*gift.values, *(name for name in gift.media if name != "image" or "image" in wanted)]
        self.status.set(tr("scrape.search.filled", names=", ".join(map(shown_name, names))))
        self.info_panel.text.focus_set()

    def discard_scraped(self) -> str | None:
        """Everything that came from ScreenScraper goes again, after a question; what to show about it."""
        from workbench_db import load_game_info
        from workbench_scrape_run import discard_scraped, scraped_games

        root = self.collection_root
        try:
            games = self._wait_for(lambda: scraped_games(root))
            if not games:
                return tr("scrape.discard.nothing")
            if not self.ask("question", "ScreenScraper", tr("scrape.discard.question", count=_count(len(games))),
                            (("scrape.discard.yes", True), ("settings.cancel", False)), False):
                return None
            self._wait_with_banner(tr("scrape.discard.running"), lambda: discard_scraped(root))
            self._overview_rows = None
            self._refresh_golden_states(self.config_loader(), {folder for folder, _rom in games})
            if self.review is not None and self.directory is not None and self.overview_panel is None:
                self._game_info = load_game_info(self.directory)
                self._reopen_list = True  # files that were no game count again: close_settings reads it anew
        except (OSError, ValueError) as error:
            return str(error)
        self.status.set("")
        return tr("scrape.discard.done", count=_count(len(games)))

    def scrape(self) -> None:
        """Scrape... on the golden copy's page (Merkliste 163): what the kept games lack comes from ScreenScraper,
        after a question that names the games and the requests; during the run the button stops it."""
        if self.scrape_stop is not None:
            self.scrape_stop.set()
            self.golden_panel.show_scraping(True)
            self.status.set(tr("scrape.stopping"))
            return
        if not self._golden_page_free():
            return
        logins = self._screenscraper_logins()
        if logins is None:
            return
        row = self.golden_panel.selected()
        one = [(tr("scrape.only", folder=row.name), row.name)] if row is not None else []
        only = self.ask("question", "ScreenScraper", tr("scrape.scope"),
                        [*one, ("scrape.all", ""), ("settings.cancel", None)], row.name if row is not None else "")
        if only is not None:
            self._scrape(logins, only)

    def _scrape(self, logins, only: str) -> None:
        """The folder only, or all of them (""), with this account."""
        from workbench_scrape_run import error_text, load_check, load_choice, prepare_run, run_scrape
        from workbench_screenscraper import LOGIN, Client

        title, root, okay = "ScreenScraper", self.collection_root, (("dialog.ok", True),)
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("window.analysis_failed_title"), str(error), parent=self.root)
            return
        wanted, language = load_choice(self.settings_path)
        stop, jobs = threading.Event(), []
        client = Client(*logins, stop=stop)

        def planned(plan, error) -> None:
            self.scrape_stop = None
            self.golden_panel.show_scraping(False)
            self.status.set("")
            if error is not None and error == error_text(LOGIN):  # ask for the account, then go on (Merkliste 246)
                again = self._screenscraper_logins(error)
                if again is not None:
                    self._scrape(again, only)
            elif error is not None:
                self.ask("error", title, error, okay, True)
            elif plan is None or stop.is_set():
                return
            elif not plan.jobs:
                self.ask("info", title, "\n".join([tr("scrape.nothing"), *plan.left_out()]), okay, True)
            elif self.ask("question", title, plan.message(), (("scrape.start", True), ("settings.cancel", False)), True):
                self.scrape_stop = stop
                jobs.extend(plan.jobs)
                self._in_background(lambda report: run_scrape(plan, client, config, report, stop), finished,
                                    writing=True, banner=tr("scrape.patience"))

        def finished(outcome, error) -> None:
            self.scrape_stop = None
            self.golden_panel.show_scraping(False)
            self.status.set("")
            # also after an error: the games filled before it are in the database
            folders = {job.folder for job in jobs} if outcome is None else \
                {folder for folder, _rom in [*outcome.filled, *outcome.no_games]}
            try:
                self._refresh_golden_states(config, folders)
            except Exception as problem:  # the report must come in any case
                self.status.set(str(problem) or type(problem).__name__)
            if error is not None:
                self.had_errors = True
                self.ask("error", title, error, okay, True)
            else:
                self.ask("warning" if outcome.error or outcome.disk_error else "info", title, outcome.message(),
                         okay, True)
            if self.golden_panel is not None:
                self.golden_panel.tree.focus_set()

        self.scrape_stop = stop
        check = load_check(self.settings_path)
        self._in_background(lambda report: prepare_run(root, config, client, wanted, language, only or None, report, check),
                            planned, banner=tr("scrape.connecting"))

    def _refresh_golden_states(self, config, folders) -> None:
        """The states of these platforms after a change of the database, on the golden copy's page and in the
        overview behind it. The page stays open, with its profile: computing the whole overview anew showed the
        collection for a long time after a run."""
        from workbench_db import refresh_rows

        golden, overview_panel, root = self.golden_panel, self.overview_panel, self.collection_root
        if overview_panel is None or not folders:
            return

        def work(report):
            rows = list(overview_panel.rows.values())
            for number, folder in enumerate(sorted(folders)):
                report(folder, number, len(folders))
                rows = refresh_rows(root, config, rows, root / folder)
            return rows

        before = dict(overview_panel.rows)
        for row in self._wait_with_banner(tr("overview.loading"), work, counted=True):
            if row is not before.get(row.folder):
                overview_panel.set_row(row)
        if golden is None:
            return
        for row in golden.rows.values():
            now = overview_panel.rows.get(row.platform)
            if now is not None and row.state != "scraped":
                row.state = now.golden
        golden.show()
        if self.info_panel is None:
            golden.tree.focus_set()

    def close_golden(self) -> None:
        if self.golden_panel is None or self._golden_busy():
            return
        self.golden_panel.frame.destroy()
        self.golden_panel = None
        self._golden_bars(False)
        self.status.set(getattr(self, "_overview_status", ""))
        if self.overview_panel is not None:
            self.overview_panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            self.overview_panel.tree.focus_set()

    def open_golden_view(self, platform: str, state: str | None = None, at=None) -> None:
        """Enter on a row of the golden copy: its folder's fields and its games in columns that sort; g or Esc lead
        back to the rows. at: the game of the search the list opens at."""
        from workbench_golden import golden_page

        root = self.collection_root
        self._open_games(self._wait_for(lambda: golden_page(root, platform, state)),
                         f"{at.folder}/{at.file}" if at is not None else None)

    def open_device_games(self, profile, device, at: str | None = None) -> None:
        """Enter on a device: all its games, with what goes along and why the others do not."""
        from workbench_devices import device_page
        from workbench_export import backend_label

        root = self.collection_root
        try:
            page = self._wait_with_banner(
                tr("profile.working", name=profile.name, target=backend_label(profile.backend)),
                lambda report: device_page(root, profile, device, report), counted=True)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("profile.label").rstrip(" :"), str(error), parent=self.root)
            return
        self._open_games(page, at)

    def _open_games(self, page, at: str | None) -> None:
        """The page with these games; at: the one of the search it opens at, with its view on top."""
        from workbench_golden import golden_folder

        if self.games_search.get():  # the page opens with everything it has
            self.games_search.set("")
        self.filters["device" if page.device else "games"].clear()
        panel = self.info_panel = GoldenGamesPanel(self, page, golden_folder(self.collection_root))
        if self.golden_panel is not None:
            self.golden_panel.frame.pack_forget()
        panel.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        panel.focus_list()
        if page.device:
            panel.show_going()
        if at is not None and panel.tree.exists(at):
            panel.highlight(at)
            panel.from_hit = True
            panel.open()

    def open_golden_game(self, game) -> None:
        """Enter on a game of the golden copy's page: its file, where it came from, what its gamelist.xml says and
        its media, as the game view of a platform; Enter, g or Esc lead back to the games."""
        page = self.info_panel
        if page is None or page.kind != "golden":
            return
        page.look_at(game)
        info = self.info_panel = GamePanel(self, "golden_game", self._golden_view(page, game), page.folder, page.from_hit)
        info.back, info.game = page, game
        info.show(info.view)  # the button names what it does with this game
        page.frame.pack_forget()
        info.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        self._show_place(info)
        info.text.focus_set()
        if page.versions is None and page.platform is not None:
            self._look_for_versions(page)

    def _golden_view(self, page, game):
        from workbench_gameview import golden_game_view, versions_of

        versions = versions_of(self.collection_root, game, page.versions) if page.versions else None
        return golden_game_view(game, page.golden, self._wanted(), versions)

    def _wanted(self):
        """What counts as missing: the choice in the ScreenScraper settings."""
        from workbench_scrape_run import load_choice

        return load_choice(self.settings_path)[0]

    def _look_for_versions(self, page) -> None:
        """The other files of the platform's games in the collection, once per page, in the background; the game's
        view shows them as soon as they are there."""
        from workbench_gameview import versions_by_file

        root, platform, loader = self.collection_root, page.platform, self.config_loader
        page.versions = {}

        def work(hand_over) -> None:
            try:
                hand_over(versions_by_file(root, platform, loader()))
            except (OSError, ValueError):  # the view does without them
                hand_over({})

        def found(versions) -> None:
            if page.versions:
                return  # t read them meanwhile, and may have changed one
            page.versions = versions
            view = self.info_panel
            if versions and view is not None and view.kind == "golden_game" and view.back is page:
                view.show(self._golden_view(page, view.game))

        self._aside(work, found)

    # Another version of a game of the golden copy (P6, step 4) ------------------------------------

    def other_version(self) -> None:
        """t and the button, on the games' page and in a game's view: a menu with the files the collection has of
        this game; the one chosen comes at the next F12."""
        view = self.info_panel
        if view is None or view.kind not in ("golden", "golden_game") or self._questions or self._busy is not None:
            return
        menu = self.version_menu()
        if menu is None:
            return
        button = view.version_button
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            menu.grab_release()

    def version_menu(self) -> tk.Menu | None:
        """Its entries; None (and the reason in the status row) where there is nothing to choose."""
        from workbench_games_page import game_versions
        from workbench_gameview import versions_by_file

        view = self.info_panel
        page = view.back if view.kind == "golden_game" else view
        games = [view.game] if view.kind == "golden_game" else page.selected_games()
        if len(games) != 1:
            self.status.set(tr("version.one"))
            return None
        game, root = games[0], self.collection_root
        page.look_at(game)
        if not page.versions and page.platform is not None:
            try:
                config = self.config_loader()
                page.versions = self._wait_with_banner(tr("version.reading"),
                                                       lambda: versions_by_file(root, page.platform, config))
            except (OSError, ValueError) as error:
                self.status.set(str(error))
                return None
            self.status.set("")
        versions, problem = game_versions(root, game, page.versions)
        if problem is not None:
            self.status.set(tr(f"version.{problem}", name=game.name))
            return None
        if getattr(self, "_version_menu", None) is not None:
            self._version_menu.destroy()
        menu = self._version_menu = _dark_menu(self.root)
        menu.add_command(label=tr("version.title", name=game.name), state="disabled")
        menu.add_separator()
        kept = self._version_kept = tk.IntVar(self.root, next(
            (number for number, version in enumerate(versions) if version.kept), -1))
        for number, version in enumerate(versions):
            menu.add_radiobutton(label=version.name, accelerator=version.size, variable=kept, value=number,
                                 command=lambda version=version: self.take_version(page, game, version))
        return menu

    def take_version(self, page, game, version) -> None:
        from workbench_games_page import choose_version

        try:
            config = self.config_loader()
            changed = choose_version(self.collection_root, game, page.versions, version, config)
        except (OSError, ValueError) as error:
            self.status.set(str(error))
            return
        if changed:
            self._refresh_golden_states(config, {page.platform})
            page.show()
            page.summary.configure(text=page.summary_text())
            view = self.info_panel
            if view is not None and view.kind == "golden_game":
                view.show(self._golden_view(page, game))
        self.status.set(tr("version.done", file=version.name, name=game.name) if changed and game.leaving
                        else tr("version.back", name=game.name))

    def show_games_view(self, view: str | None = None) -> None:
        """The buttons beside the filters and z: the games of the golden copy as pictures or as a list."""
        if not self._golden_games_page():
            return
        page = self.info_panel
        page.show_view(view or ("list" if page.view == PICTURES else PICTURES))
        self._refresh_filter()
        page.focus_list()

    def _aside(self, work, take) -> None:
        """Runs work(hand_over) in a thread while the window goes on as usual; take gets in the main thread what
        was handed over. For what may come a little later: pictures, the versions of a game."""
        answers = queue.Queue()
        gc.disable()  # as for the analysis: Tk objects must not be collected in the worker thread
        worker = threading.Thread(target=work, args=(answers.put,), daemon=True)
        self._workers.append(worker)
        worker.start()

        def poll() -> None:
            running = worker.is_alive()
            while not answers.empty():
                take(answers.get())
            if running:
                self.root.after(20, poll)
            else:
                self._enable_gc_when_idle()

        self.root.after(5, poll)

    def _games_in_order(self) -> tuple[list, int]:
        """(the games of the page or list behind the game's view, the place of the one shown)."""
        page = getattr(self.info_panel, "back", None)
        if page is not None:
            chosen = page.cursor()
            return page.order, page.order.index(chosen) if chosen in page.order else -1
        games = [row for row in self.tree.get_children() if not self._is_separator(row)]
        row = self.tree.focus()
        while row and self.tree.parent(row):
            row = self.tree.parent(row)
        return games, games.index(row) if row in games else -1

    def _show_place(self, panel) -> None:
        games, at = self._games_in_order()
        panel.place.configure(text=f"{at + 1} / {len(games)}" if at >= 0 else "")
        panel.previous_button.state(["!disabled"] if at > 0 else ["disabled"])
        panel.next_button.state(["!disabled"] if 0 <= at < len(games) - 1 else ["disabled"])

    def page_game(self, step: int) -> None:
        """Page Up and Page Down in a game's view: the previous or next game, in the order and with the filter of
        the list behind it."""
        panel = self.info_panel
        if not isinstance(panel, GamePanel) or self._questions or self.keys_panel is not None:
            return
        games, at = self._games_in_order()
        if not 0 <= at + step < len(games):
            self.status.set(tr("game.view.no_more"))
            return
        self.status.set("")
        if panel.kind == "golden_game":
            page, item = panel.back, games[at + step]
            page.choose(item)
            panel.game = page.games[item]
            panel.show(self._golden_view(page, panel.game))
        else:
            self._select_neighbor(step)
            highlighted = self._highlighted()
            if highlighted is None:
                return
            panel.folder = highlighted[1].path.parent
            panel.show(self._list_view(highlighted))
        self._show_place(panel)

    def _list_view(self, highlighted):
        from workbench_gameview import game_view

        return game_view(*highlighted, self._game_info, lambda entry: format_kb(entry.size()), self.directory,
                         self._wanted())

    def _open_golden_folder(self) -> None:
        """o in the view of the golden copy: its folder in Explorer."""
        from workbench_golden import open_in_file_manager

        if self.edit_panel is not None:
            return
        info = self.info_panel
        if info is not None and info.kind in ("golden", "golden_game", "game"):
            folder = info.folder
        elif self.golden_panel is not None and info is None:
            if self.golden_panel.devices:
                device = self.golden_panel.device
                if device is None or not device.online:
                    return
                folder = Path(device.target)
                while not folder.is_dir() and folder.parent != folder:  # nothing exported there yet
                    folder = folder.parent
            else:
                row = self.golden_panel.selected()
                folder = self.golden_panel.golden / row.name if row is not None else self.golden_panel.golden
        else:
            return
        if folder is None:
            return
        error = open_in_file_manager(folder)
        self.status.set(tr("golden.view.open_failed", folder=folder, error=error) if error
                        else tr("golden.view.opened", folder=folder))

    # The keys ---------------------------------------------------------------------------------

    def _show_short_keys(self) -> None:
        """The few keys of the page, above the status; F1 or ? shows all."""
        from workbench_keys import DEVICES, GAME, GAMES, GAMES_PROFILE, GOLDEN, LIST, OVERVIEW, short_keys

        if self._filter_place() in ("games", "device"):
            context = GAMES if self.info_panel.page.selection is None else GAMES_PROFILE
        elif self.info_panel is not None or self.edit_panel is not None or self.profile_form is not None \
                or self.settings_panel is not None or self.folder_panel is not None or self.keys_panel is not None \
                or self.dat_panel is not None:
            context = GAME  # these pages name their own keys
        elif self.golden_panel is not None:
            context = DEVICES if self.golden_panel.devices else GOLDEN
        else:
            context = OVERVIEW if self.overview_panel is not None else LIST
        if context == self._short_keys_shown:
            return
        self._short_keys_shown = context
        for child in self.short_keys.winfo_children():
            child.destroy()
        for key, text in short_keys(context):
            part = ttk.Frame(self.short_keys)
            ttk.Label(part, text=key, font=self.bold_font, foreground=_KEEP_TEXT).pack(side="left", padx=(0, 6))
            ttk.Label(part, text=text, foreground="#bbbbbb").pack(side="left")
        self._fit_short_keys()

    def _fit_short_keys(self) -> None:
        """As many keys as fit in one line; the help (F1), always the last one, stays in any case."""
        parts = self.short_keys.winfo_children()
        if not parts:
            return
        self.short_keys.update_idletasks()
        room = self.short_keys.winfo_width() - 32
        if room <= 0:
            room = sum(part.winfo_reqwidth() + 24 for part in parts)
        used = parts[-1].winfo_reqwidth() + 24
        shown = []
        for part in parts[:-1]:
            used += part.winfo_reqwidth() + 24
            if used > room:
                break
            shown.append(part)
        for part in parts:
            part.pack_forget()
        for part in [*shown, parts[-1]]:
            part.pack(side="left", padx=(0, 24))

    def toggle_keys(self) -> str:
        """F1 and ? show all keys of the current view in place of the list, and a second time close them."""
        if self.keys_panel is not None:
            self.close_keys()
        elif (not self._questions and self.settings_panel is None and self.folder_panel is None
              and self.edit_panel is None and self.dat_panel is None):
            self.open_keys()
        return "break"

    def open_keys(self) -> None:
        from workbench_keys import GAME, GAMES, LIST, OVERVIEW

        if self.keys_panel is not None:
            return
        context = GAMES if self._golden_games_page() else OVERVIEW if self.overview_panel is not None else \
            GAME if self.info_panel is not None else LIST
        panel = self.keys_panel = KeysPanel(self, context)
        if self.info_panel is not None:  # over the game view or the report, which come back afterwards
            self.info_panel.frame.pack_forget()
            panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
        elif self.overview_panel is not None:
            self.overview_panel.frame.pack_forget()  # comes back when the keys close
            panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            self._grow_to_fit()
        else:
            self._show_panel(panel.frame)

    def close_keys(self) -> None:
        if self.keys_panel is None:
            return
        self.keys_panel.frame.destroy()
        self.keys_panel = None
        if self.info_panel is not None:
            self.info_panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
        elif self.overview_panel is not None:
            self.overview_panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            self._fit_bottom_row()
            self.overview_panel.tree.focus_set()
        else:
            self._hide_panel()

    def _scan_all_key(self) -> None:
        if self._overview_keys_work():
            self.scan_all()

    def _no_games_key(self) -> None:
        if self._overview_keys_work():
            self.overview_panel.toggle_no_games()
        elif self.review is not None and not self._list_locked():
            self.toggle_no_game()

    # Game information: n, i and g in the list -------------------------------------------------

    def _in_collection(self) -> bool:
        """The open folder is a platform of a roms folder (from its overview or opened on its own)."""
        from workbench_db import collection_root

        return self.directory is not None and collection_root(self.directory) is not None

    def _highlighted(self):
        """(game, file) of the highlighted row; None if no file is highlighted.
        A game's heading row (with only the names shown) stands for its first file, a kept one first."""
        row = self.tree.focus()
        if row in self._games:
            result = self._games[row]
            entries = result.keep + result.marked
            return (result, entries[0]) if entries else None
        if row not in self._files:
            rows = [row for row in self.tree.selection() if row in self._files]
            row = rows[-1] if rows else None
        return self._files.get(row) if row else None

    def toggle_no_game(self) -> None:
        """n: the selected files are no game (BIOS files, say), or games again."""
        from workbench_db import load_game_info, toggle_no_game

        rows = [row for row in self.tree.selection() if row in self._files]
        if not rows:
            return
        if not self._in_collection():
            self.status.set(tr("game.only_collection"))
            return
        names = [self._files[row][1].path for row in rows]  # their own folders: a planned merge has several
        no_game = toggle_no_game(self.directory, names)
        self._game_info = load_game_info(self.directory)
        self._show_name_column()
        self._show_all_groups()
        self._restore_selection(rows)
        self.status.set(tr("game.now_no_game" if no_game else "game.now_game", count=len(names)))

    def _file_double_clicked(self, event) -> str | None:
        row = self.tree.identify_row(event.y)
        if row not in self._files or self._list_locked():
            return None
        self.tree.selection_set(row)
        self.tree.focus(row)
        self.open_info("game")
        return "break"

    def toggle_game_view(self) -> None:
        self._toggle_info("game")

    def _enter_key(self) -> None:
        """Enter in the list opens the game view, and in the game view the medium chosen there."""
        if self._questions or self.edit_panel is not None or self.keys_panel is not None:
            return
        if isinstance(self.info_panel, GamePanel):
            self.info_panel.open_medium()
        elif self.info_panel is not None and self.info_panel.kind == "golden":
            self.info_panel.open()  # the golden copy's page: the game highlighted
        elif self.info_panel is None:
            self.toggle_game_view()

    def _edit_key(self) -> None:
        """e in the game view: the form for the game's information; on the golden copy's page: the profile's; on
        the games of a folder of the golden copy and in the view of one of them: the game's (Merkliste 32)."""
        if self._golden_page_free():
            self.edit_profile()
            return
        if (self.info_panel is not None and self.info_panel.kind in ("golden", "golden_game") and not self._questions
                and self._busy is None and self.keys_panel is None and self.edit_panel is None):
            self.open_golden_edit()
            return
        if (self.info_panel is not None and self.info_panel.kind == "game" and not self._questions
                and self.keys_panel is None):
            self.open_edit()

    def open_edit(self) -> None:
        highlighted = self._highlighted()
        if highlighted is None or self.edit_panel is not None:
            return
        result, entry = highlighted
        from workbench_db import info_of

        info = info_of(self._game_info, entry.path)
        if info is not None and info.get("kind") == "no_game":
            self.status.set(tr("game.no_game"))
            return
        self.close_info()
        panel = self.edit_panel = EditPanel(self, result, entry, info)
        self._show_panel(panel.frame)
        panel.first.focus_set()

    def open_golden_edit(self) -> None:
        """e on a game of the golden copy: the form, filled with what the database knows about its file in the
        collection; saved there (Merkliste 32), the collection itself stays as it is."""
        from workbench_golden import golden_game_info

        panel = self.info_panel
        game = panel.selected() if panel.kind == "golden" else getattr(panel, "game", None)
        if game is None:
            self.status.set(tr("game.no_selection"))
            return
        info = golden_game_info(self.collection_root, game)
        if info is not None and info.get("kind") == "no_game":
            self.status.set(tr("game.no_game"))
            return
        if info is None:  # nothing known yet: the form starts from what its gamelist.xml says
            info = dict(game.info)
        edit = self.edit_panel = EditPanel(self, None, None, info, name=game.file)
        edit.golden = (game, panel)
        panel.frame.pack_forget()
        edit.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        edit.first.focus_set()

    def _close_golden_edit(self, saved: bool) -> None:
        """Back from the form to the games of the golden copy or to the game's view, as it was opened."""
        game, panel = self.edit_panel.golden
        self.edit_panel.frame.destroy()
        self.edit_panel = None
        if panel.kind == "golden_game":  # its view again, with what was saved
            back = panel.back
            panel.frame.destroy()
            self.info_panel = back
            if saved:
                back.show()
            self.open_golden_game(game)
            return
        if saved:
            panel.show()
        panel.frame.pack(fill="both", expand=True)
        self._refresh_locks()
        panel.focus_list()

    def close_edit(self, reopen: bool = True) -> None:
        """Back to the game view, without saving."""
        if self.edit_panel is None:
            return
        if self.edit_panel.golden is not None:
            self._close_golden_edit(saved=False)
            return
        self.edit_panel.frame.destroy()
        self.edit_panel = None
        self._hide_panel()
        if reopen:
            self.open_info("game")

    def save_edit(self) -> None:
        """Saves the form; a wrong value is named and the form stays open."""
        from workbench_db import edit_game, load_game_info

        panel = self.edit_panel
        if panel is None:
            return
        if panel.golden is not None:
            from workbench_golden import edit_golden_game

            try:
                changed = edit_golden_game(self.collection_root, panel.golden[0], panel.values())
            except (OSError, ValueError) as error:
                messagebox.showerror(tr("game.edit.error_title"), str(error), parent=self.root)
                return
            self._close_golden_edit(saved=True)
            self.status.set(tr("game.edit.saved", count=len(changed)) if changed else tr("game.edit.unchanged"))
            return
        try:
            changed = edit_game(self.directory, panel.entry.path, panel.values())
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("game.edit.error_title"), str(error), parent=self.root)
            return
        self._game_info = load_game_info(self.directory)
        self.close_edit(reopen=False)
        self._show_name_column()
        self._show_all_groups()
        self.open_info("game")
        self.status.set(tr("game.edit.saved", count=len(changed)) if changed else tr("game.edit.unchanged"))

    def toggle_report(self) -> None:
        self._toggle_info("report")

    def _toggle_info(self, kind: str) -> None:
        if self.keys_panel is not None:
            return
        if self.info_panel is not None:
            if self.info_panel.kind == kind:
                self.leave_info()
            return
        if self.review is not None and not self._list_locked():
            self.open_info(kind)

    def open_info(self, kind: str) -> None:
        """Everything known about the highlighted game, or the platform's gamelist report."""
        from workbench_db import gamelist_report
        from workbench_view import report_blocks

        if not self._in_collection():
            self.status.set(tr("game.only_collection"))
            return
        if kind == "game":
            highlighted = self._highlighted()
            if highlighted is None:
                self.status.set(tr("game.no_selection"))
                return
            panel = self.info_panel = GamePanel(self, kind, self._list_view(highlighted), highlighted[1].path.parent,
                                                self._from_hit)
            self._show_panel(panel.frame)
            self._show_place(panel)
            panel.text.focus_set()
            return
        report = gamelist_report(self.directory)
        panel = self.info_panel = InfoPanel(self, kind, tr("report.title", platform=self.directory.name), "",
                                            report_blocks(report))
        self._show_panel(panel.frame)

    def leave_info(self) -> None:
        """Esc, q or g: one step back; from a game the search found straight to the search, not to the list below."""
        panel = self.info_panel
        found = panel is not None and (panel.back.from_hit if panel.kind == "golden_game"
                                       else panel.kind == "game" and self._from_hit)
        self.close_info()
        if found and panel.kind == "golden_game":
            self.close_info()  # its folder's games as well
        elif found:
            self.back_to_overview()

    def show_in_list(self) -> None:
        """p in the view of a game the search found: its platform's list, or its folder's games, at this game."""
        panel = self.info_panel
        if panel is None or self._questions or self.edit_panel is not None or self.keys_panel is not None:
            return
        if panel.kind == "golden_game" and panel.back.from_hit:
            panel.back.from_hit = False
        elif panel.kind == "game" and self._from_hit:
            self._from_hit = False
        else:
            return
        self.close_info()

    def close_info(self) -> None:
        if self.info_panel is None:
            return
        back = self.info_panel.back if self.info_panel.kind == "golden_game" else None
        golden = self.info_panel.kind == "golden"
        changed = golden and getattr(self.info_panel, "changed", False)
        self.info_panel.frame.destroy()
        self.info_panel = back
        if back is not None:  # a game of the golden copy: back to its platform's games
            back.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            back.focus_list()
            return
        if golden and self.golden_panel is not None:  # back to the golden copy's rows it lay on
            self.golden_panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            panel = self.golden_panel
            if panel.devices:
                panel.show()
                if changed:  # a game chosen, locked or freed: compared again
                    panel.check(panel.profile.name if panel.profile is not None else None)
            self.golden_panel.tree.focus_set()
            return
        if golden and self.overview_panel is not None:  # back to the overview it lay on
            self.overview_panel.frame.pack(fill="both", expand=True)
            self._refresh_locks()
            self.overview_panel.tree.focus_set()
            return
        self._hide_panel()

    def _hide_empty_key(self) -> None:
        if self._overview_keys_work():
            self.overview_panel.toggle_hide_empty()

    def _deep_scan_key(self) -> None:
        if self._overview_keys_work():
            self.overview_panel.show_scan_menu(full=True)

    def _close_settings_key(self) -> None:
        if self.settings_panel is not None and not self._questions:
            self.close_settings()

    def _filter_place(self) -> str | None:
        """What the filter field works on now: the files ("list"), the platforms of the overview or the folders of
        the golden copy; None while something else lies on top."""
        if not self._list_locked():
            return "list"
        if (self.settings_panel is not None or self.folder_panel is not None or self.keys_panel is not None
                or self.edit_panel is not None or self.profile_form is not None or self.dat_panel is not None
                or self._questions):
            return None
        if self.info_panel is not None:
            if self.info_panel.kind != "golden":
                return None
            return "device" if self.info_panel.page.device else "games"
        if self.golden_panel is not None:
            return "devices" if self.golden_panel.devices else "golden"
        return "overview" if self.overview_panel is not None else None

    def _filter_text(self) -> tk.StringVar:
        return {"overview": self.platform_search, "golden": self.golden_search,
                "games": self.games_search, "device": self.games_search,
                "devices": self.devices_search}.get(self._filter_place(), self.search)

    def _refresh_filter(self) -> None:
        place = self._filter_place()
        self.search_entry.state(["disabled"] if place is None else ["!disabled"])
        if place is not None:
            self.search_entry.configure(textvariable=self._filter_text())
            self.search_hint.configure(text=tr(f"way.search_{place}", platform=self._platform_name(place))
                                       if place != "list" or self.info.get() else tr("window.filter").rstrip(" :"))
        self._show_search_hint()
        if place in (None, "devices"):  # devices have no filters
            self.filter_bar.pack_forget()
        else:
            if not self.filter_bar.winfo_manager():
                self.filter_bar.pack(fill="x", after=self.search_row)
            self.filter_bar.show(place, self.filters[place])

    def _platform_name(self, place: str) -> str:
        return self.info_panel.platform_name if place == "games" else self.info.get()

    def _show_search_hint(self, focused: bool | None = None) -> None:
        """The grey words in the empty field; while one types they are gone and Esc stands at the right."""
        if focused is None:
            focused = self.root.focus_get() is self.search_entry
        if focused or self._filter_text().get():
            self.search_hint.place_forget()
        else:
            self.search_hint.place(x=8, rely=0.5, anchor="w")
        self.search_key.configure(text=tr("keys.esc") if focused else "/")

    def focus_search(self) -> str | None:
        if self._filter_place() is None or self._golden_busy():
            return None
        self.search_entry.focus_set()
        self.search_entry.selection_range(0, "end")
        self.search_entry.icursor("end")
        return "break"

    def leave_search(self, clear: bool = False) -> str:
        """Shows the current result at once and returns to the list; Esc also clears the search."""
        if clear:
            self._filter_text().set("")
        self._apply_search()
        if self._filter_place() in ("games", "device"):
            self.info_panel.focus_list()
            return "break"
        panel = {"overview": self.overview_panel, "golden": self.golden_panel, "devices": self.golden_panel}.get(self._filter_place(), self)
        panel.tree.focus_set()
        return "break"

    def _search_changed(self) -> None:
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(_SEARCH_DELAY_MS, self._apply_search)

    def _apply_search(self) -> None:
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        place = self._filter_place()
        if place not in (None, "devices"):
            self.filter_bar.show(place, self.filters[place])
        if place == "overview":
            self.overview_panel.searched()
            return
        if place in ("golden", "devices"):
            self.golden_panel.searched()
            return
        if place in ("games", "device"):
            self.info_panel.searched()
            return
        if place is None:
            return  # the field was left behind by another page, which reads its text when it comes back
        self._show_all_groups()
        # Rows hidden by the search leave the selection; x and k should work on what is shown.
        if not self.tree.selection():
            self._select_first_file()

    def _show_all_groups(self) -> None:
        if self.review is None:
            return
        selection = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self._striped.clear()
        self._hide_nothing_to_do()
        if self.review.nothing_to_do() and self.filters["list"].state in (workbench_filter.MARKED,
                                                                          workbench_filter.REMOVED):
            self._show_nothing_to_do()
            self._show_count(0)
            return
        visible = self.list_filter.visible(self.review, self.search.get())
        self._show_count(len(visible))
        from workbench_view import name_sort_key

        visible.sort(key=lambda result: name_sort_key(result, self._game_info))  # the shown name (Merkliste 59)
        if self._sorted_by_genre():
            from workbench_genres import sort_key
            from workbench_view import game_genre

            visible.sort(key=lambda result: sort_key(game_genre(result, self._game_info)))  # stable: names stay in order
        elif self.list_sort != "name" and self._sorted_by(self.list_sort):
            from workbench_view import fact_sort_key

            visible.sort(key=lambda result: fact_sort_key(self.list_sort, result, self._game_info))
        compact = self.compact.get()
        for index, result in enumerate(visible):
            group_id = self._group_ids[id(result)]
            if index % 2:
                self._striped.add(group_id)
            if index and not compact:  # only the names: one game below the other, without lines
                self.tree.insert(
                    "", "end", group_id + _SEPARATOR_SUFFIX, text=_LINE_TEXT, values=(_LINE_TEXT,) * 6,
                    tags=("separator",),
                )
            self.tree.insert(
                "", "end", group_id, text=self._heading(result), open=not compact,
                values=(self._heading_note(result), "", self._genre_label(result), *self._facts(result)),
                tags=self._tags(group_id, "problem" if result.problems else "game"),
            )
            self._fill_group(result)
        self._measure_list()
        self._restore_selection(selection)
        self._update_status()
        # Also when an analysis ends during typing: In the list, the next letter could be an x or k.
        if self.root.focus_get() is not self.search_entry and not self._list_locked():
            self.tree.focus_set()

    def _note_scrolled(self, first: str, last: str) -> None:
        self.note_scrollbar.set(first, last)
        fits = float(first) <= 0 and float(last) >= 1
        if fits and self.note_scrollbar.winfo_manager():
            self.note_scrollbar.pack_forget()
        elif not fits and not self.note_scrollbar.winfo_manager():
            self.note_scrollbar.pack(side="bottom", fill="x", before=self.tree)

    def _measure_list(self, games=None) -> None:
        """What the longest name and the longest note of the list need; measured in bold, the widest font.
        games: only these changed (k, x), the others need what they needed."""
        names, notes = set(), set()
        before = (0, 0) if games is None else self._wanted_widths
        for game in self.tree.get_children() if games is None else games:
            if game.endswith(_SEPARATOR_SUFFIX):
                continue
            notes.add(self.tree.set(game, "hint"))
            for section in self.tree.get_children(game):
                for row in self.tree.get_children(section):
                    names.add(self.tree.item(row, "text"))
                    notes.add(self.tree.set(row, "hint"))

        def widest(texts) -> int:  # measuring is slow: only the longest ones
            longest = sorted(texts, key=len, reverse=True)[:20]
            return max((self.bold_font.measure(text) for text in longest), default=0)

        indent = round(self.root.winfo_fpixels(ttk.Style(self.root).lookup("Treeview", "indent") or 20))  # may be "15p"
        self._wanted_widths = (max(widest(names) + 4 * indent, before[0]), max(widest(notes) + 24, before[1]))
        self._fit_list_columns()

    def _fit_list_columns(self) -> None:
        """The note gets the width of its longest text; the file name keeps up to half of the window."""
        width = self.tree.winfo_width()
        if width <= 1 or not self._wanted_widths[1]:
            return
        others = sum(self.tree.column(column, "width") for column in self.tree["displaycolumns"] if column != "hint")
        name = max(min(self._wanted_widths[0], width // 2), 200)
        note = max(self._wanted_widths[1], width - others - name)
        if note + others + name <= width:  # all fits: the space left over goes to both
            spare = width - others - self._wanted_widths[0] - self._wanted_widths[1]
            name = self._wanted_widths[0] + max(spare, 0) // 2
            note = width - others - name
        if (width, name, note, others) == self._set_widths:
            return  # a width the user dragged stays
        self._set_widths = (width, name, note, others)
        self.tree.column("#0", width=name, minwidth=name if name + others + note > width else 200)  # else Tk narrows it
        self.tree.column("hint", width=note, minwidth=self._wanted_widths[1])

    def _show_count(self, shown: int) -> None:
        """Beside the platform: how many of its games are shown."""
        total = len(self.review.results) if self.review is not None else 0
        self._shown = shown
        self.shown_count.set("" if self.review is None else workbench_filter.shown_count(shown, total))

    def _show_nothing_to_do(self) -> None:
        self.status.set(tr("window.nothing_to_do_status"))
        self.nothing_label.place(in_=self.tree, relx=0.5, rely=0.5, anchor="center")
        self.nothing_label.lift()
        self._blink(visible=True)

    def _hide_nothing_to_do(self) -> None:
        if self._blink_job is not None:
            self.root.after_cancel(self._blink_job)
            self._blink_job = None
        self.nothing_label.place_forget()

    def _blink(self, visible: bool) -> None:
        self.nothing_label.configure(foreground=_WHITE if visible else _BLACK)
        self._blink_job = self.root.after(_BLINK_MS, self._blink, not visible)

    def _tags(self, group_id: str, *tags: str) -> tuple:
        return tags + ("striped",) if group_id in self._striped else tags

    def _fill_group(self, result) -> None:
        group_id = self._group_ids[id(result)]
        # k and x may change the first kept file, and with it the name and the information
        self.tree.item(group_id, text=self._heading(result))
        self.tree.set(group_id, "hint", self._heading_note(result))
        for column, value in zip(("rating", "players", "year"), self._facts(result)):
            self.tree.set(group_id, column, value)
        self.tree.delete(*self.tree.get_children(group_id))
        if result.keep:
            section = self.tree.insert(
                group_id, "end", f"{group_id}k", text=tr("window.section.keep"), open=True,
                tags=self._tags(group_id, "section"),
            )
            for entry in result.keep:
                self._insert_file(group_id, section, entry, "+", "keep", tr("window.by_hand_keep"))
        if result.marked:
            section = self.tree.insert(
                group_id, "end", f"{group_id}h", text=tr("window.section.marked"), open=True,
                tags=self._tags(group_id, "section"),
            )
            for entry in result.marked:
                self._insert_file(group_id, section, entry, "-", "marked", tr("window.by_hand_delete"))

    def _heading(self, result) -> str:
        from workbench_view import game_heading

        return game_heading(result, self._game_info)

    def _heading_note(self, result) -> str:
        from workbench_view import heading_note

        return heading_note(result, self._game_info)

    def _facts(self, result) -> tuple[str, str, str]:
        """Rating (stars), players and year of the game, each with the gap before the next column."""
        from workbench_view import game_facts

        facts = game_facts(result, self._game_info)
        return tuple(facts[column] + _CELL_GAP if facts[column] else "" for column in ("rating", "players", "year"))

    def _compact_changed(self) -> None:
        """Only the game names, or the files too; the highlighted game stays highlighted."""
        if self.review is None:
            return
        try:
            save_compact(self.settings_path, self.compact.get())
        except OSError as error:
            messagebox.showerror(tr("window.choice_not_saved"), str(error), parent=self.root)
        selection = self.tree.selection()
        if self.compact.get():  # the files disappear: their games take their place in the selection
            games = []
            for row in selection:
                while self.tree.parent(row):
                    row = self.tree.parent(row)
                if row not in games:
                    games.append(row)
            self.tree.selection_set(games)
        self._show_all_groups()
        if not self.compact.get() and not any(row in self._files for row in self.tree.selection()):
            game = self.tree.focus()
            row = next((row for row in self._walk(game) if row in self._files), None) if game else None
            if row:
                self._restore_selection([row])
        self.status.set(tr("window.compact_on" if self.compact.get() else "window.compact_off"))

    def toggle_compact(self) -> None:
        """z: only the game names on and off; on a golden copy's page pictures or list."""
        if self._golden_games_page():
            self.show_games_view()
            return
        if self.review is None or self._list_locked() or self.overview_panel is not None:
            return
        self.compact.set(not self.compact.get())
        self._compact_changed()

    def _insert_file(self, group_id: str, parent: str, entry, sign: str, tag: str, moved_note: str) -> None:
        from workbench_view import file_notes, shown_name

        notes = ([moved_note] if entry.moved else []) + file_notes(entry, self._game_info) + entry.notes
        tags = (tag, "moved") if entry.moved else (tag,)
        self.tree.insert(
            parent, "end", self._file_ids[id(entry)], text=f"{sign} {shown_name(entry, self.directory)}",
            values=("; ".join(notes), format_kb(entry.size()) + _CELL_GAP, "", "", "", ""),
            tags=self._tags(group_id, *tags), image=self._mark_of(entry),
        )

    def check_mark(self, shown: bool = True):
        """The mark of a verified file in the size of the font, or only its room."""
        size = max(12, round(tkfont.nametofont("TkDefaultFont").metrics("linespace") * 0.8))
        if (size, shown) not in self._check_marks:
            self._check_marks[size, shown] = tk.PhotoImage(master=self.root, data=_check_png(size, shown))
        return self._check_marks[size, shown]

    def _mark_of(self, entry):
        """What stands before a file: the mark, its room, or nothing on a platform without a list."""
        from workbench_dat import is_verified

        return self.check_mark(is_verified(entry)) if self._marks_shown else ""

    def _fit_marks(self) -> None:
        """After another font size."""
        for row, (_result, entry) in self._files.items():
            if self.tree.exists(row):
                self.tree.item(row, image=self._mark_of(entry))

    def _show_name_column(self) -> None:
        """The genre column appears when the platform has genres, as wide as its texts. The name from the
        gamelist.xml is the game's, not a file's: it stands in the game's heading (see _heading)."""
        from workbench_genres import list_label
        from workbench_view import genre_of

        genres = [list_label(genre_of(info)) for info in self._game_info.values()]
        genres = [genre for genre in genres if genre]
        font = tkfont.nametofont("TkDefaultFont")
        shown = ["size"]
        if genres:
            width = min(max(font.measure(text) for text in genres + [tr("window.column.genre") + " ▲"]) + 24, 320)
            self.tree.column("genre", width=width, minwidth=width // 2)
            shown.append("genre")
        # Rating, players and year where the platform knows them, as wide as their texts.
        from workbench_view import FACT_COLUMNS, fact_columns, game_facts

        facts = fact_columns(self._game_info)
        if facts and self.review is not None:
            values = [game_facts(result, self._game_info) for result in self.review.results]
            for column in facts:
                texts = [value[column] for value in values] + [tr(f"window.column.{column}")]
                width = max(font.measure(text + _CELL_GAP) for text in texts) + 16
                self.tree.column(column, width=width, minwidth=width)
            shown += [column for column in FACT_COLUMNS if column in facts]
        # Before the notes: long notes run past the right edge here (the terminal version wraps them instead).
        self.tree.configure(displaycolumns=(*shown, "hint"))
        self._show_sort_arrow()

    def _genre_shown(self) -> bool:
        return "genre" in self.tree["displaycolumns"]

    def _sorted_by_genre(self) -> bool:
        return self._sorted_by("genre")

    def _sortable_shown(self) -> list[str]:
        """The columns the list can be sorted by that the platform shows: genre, rating, players, year."""
        return [column for column in ("genre", "rating", "players", "year") if column in self.tree["displaycolumns"]]

    def _sorted_by(self, column: str) -> bool:
        return self.list_sort == column and column in self._sortable_shown()

    def _genre_label(self, result) -> str:
        from workbench_genres import list_label
        from workbench_view import game_genre

        return list_label(game_genre(result, self._game_info))

    def _show_sort_arrow(self) -> None:
        shown = self._sortable_shown()
        active = self.list_sort if self.list_sort in shown else "name"
        self.tree.heading("genre", text=tr("window.column.genre") + (" ▲" if active == "genre" else ""))
        for column in ("rating", "players", "year"):
            self.tree.heading(column, text=tr(f"window.column.{column}") + (" ▼" if column in ("rating", "players")
                                                                            and active == column else
                                                                            " ▲" if active == column else "")
                              + _CELL_GAP)
        self.tree.heading("#0", text=tr("window.column.file") + (" ▲" if shown and active == "name" else ""))

    def toggle_genre_sort(self) -> None:
        self.toggle_sort("genre")

    def toggle_sort(self, column: str) -> None:
        """A click on Genre, Rating, Players or Year: sorts by it; a second click sorts by name again."""
        self.sort_list("name" if self.list_sort == column else column)

    def sort_list(self, order: str) -> None:
        """Games by name (the rules' order), by genre, rating, players or year; remembered for the next start."""
        shown = self._sortable_shown()
        if self.review is None or self._list_locked() or not shown or (order != "name" and order not in shown):
            return
        self.list_sort = order
        save_list_sort(self.settings_path, order)
        self._show_sort_arrow()
        self._show_all_groups()
        if order in ("name", "genre"):
            self.status.set(tr(f"window.sorted_by_{order}"))
        else:
            self.status.set(tr("window.sorted_by_column", column=tr(f"window.column.{order}")))

    @staticmethod
    def _is_separator(row: str) -> bool:
        return row.endswith(_SEPARATOR_SUFFIX)

    def _next_row(self, row: str) -> str:
        """Returns the next visible row; "" at the end of the list."""
        children = self.tree.get_children(row)
        if children and (not row or self.tree.item(row, "open")):
            return children[0]
        while row:
            following = self.tree.next(row)
            if following:
                return following
            row = self.tree.parent(row)
        return ""

    def _previous_row(self, row: str) -> str:
        """Returns the previous visible row; "" at the start of the list."""
        previous = self.tree.prev(row)
        if not previous:
            return self.tree.parent(row)
        while self.tree.item(previous, "open") and self.tree.get_children(previous):
            previous = self.tree.get_children(previous)[-1]
        return previous

    def _move_cursor(self, step: int, extend: bool) -> str:
        """Moves the selection across the dividing lines; with extend it grows or shrinks."""
        current = self.tree.focus()
        neighbor = self._next_row if step > 0 or not current else self._previous_row
        target = neighbor(current)
        while target and self._is_separator(target):
            target = neighbor(target)
        if target:
            if not extend:
                self.tree.selection_set(target)
            elif target in self.tree.selection():
                self.tree.selection_remove(current)  # Backwards: The selection shrinks again.
            else:
                self.tree.selection_add(target)
            self.tree.focus(target)
            self.tree.see(target)
        return "break"

    def _move_game(self, step: int) -> str | None:
        """Jumps to the neighboring game and selects its first file, so that x and k work at once."""
        if self._list_locked():
            return None  # Tab moves between the fields of the settings as usual.
        self._select_neighbor(step)
        return "break"

    def _select_neighbor(self, step: int) -> None:
        game = self.tree.focus()
        while game and self.tree.parent(game):
            game = self.tree.parent(game)
        if not game:
            games = self.tree.get_children()
            target = games[0] if games else ""
        else:
            neighbor = self.tree.next if step > 0 else self.tree.prev
            target = neighbor(game)
            while target and self._is_separator(target):
                target = neighbor(target)
        if target:
            row = target if self.compact.get() else next((row for row in self._walk(target) if row in self._files),
                                                         target)
            self.tree.selection_set(row)
            self.tree.focus(row)
            # First the end, then the title: This shows the whole game if it fits.
            rows = list(self._walk(target))
            if rows:
                self.tree.see(rows[-1])
            self.tree.see(target)

    def _drop_separators_from_selection(self) -> None:
        selection = self.tree.selection()
        rows = [row for row in selection if not self._is_separator(row)]
        if len(rows) != len(selection):
            self.tree.selection_set(rows)

    def _restore_selection(self, rows) -> None:
        rows = [row for row in rows if self.tree.exists(row)]
        self.tree.selection_set(rows)
        if rows:
            self.tree.focus(rows[-1])
            self.tree.see(rows[-1])

    def _select_first_file(self) -> None:
        if self.compact.get():
            games = [row for row in self.tree.get_children() if not self._is_separator(row)]
            if games:
                self._restore_selection(games[:1])
            return
        for group_id in self.tree.get_children():
            for row in self._walk(group_id):
                if row in self._files:
                    self._restore_selection([row])
                    return

    def _walk(self, row: str):
        for child in self.tree.get_children(row):
            yield child
            yield from self._walk(child)

    def _update_status(self) -> None:
        self.status.set(workbench_filter.list_status(self.review, self.list_filter, self.search.get(), self._shown))

    def _move_selected(self, move_name: str) -> None:
        # With the settings open, the list is hidden: x and k must not change what cannot be seen.
        if self.review is None or self._list_locked():
            return
        move = getattr(self.review, move_name)
        rows = [row for row in self.tree.selection() if row in self._files]
        changed = []
        for row in rows:
            result, entry = self._files[row]
            if move(result, entry) and not any(result is other for other in changed):
                changed.append(result)
        for result in changed:
            self._fill_group(result)
        if changed:
            self._measure_list([self._group_ids[id(result)] for result in changed])
            self._restore_selection(rows)
            self._update_status()

    def swap_selected(self) -> None:
        """t on a file: it is kept instead of the one kept so far (Merkliste 208)."""
        if self.review is None or self._list_locked():
            return
        rows = self.tree.selection()
        result, entry = self._files.get(rows[0], (None, None)) if len(rows) == 1 else (None, None)
        if result is None and len(rows) == 1:
            result = self._games.get(rows[0])
        if result is None:
            self.status.set(tr("swap.pick"))
            return
        swapped = self.review.swap(result, entry)
        if isinstance(swapped, str):
            self.status.set(tr(f"swap.{swapped}"))
            return
        self._fill_group(result)
        self._measure_list([self._group_ids[id(result)]])
        self._restore_selection(rows)
        kept, discarded = swapped
        self.status.set(tr("swap.done", kept=kept.path.name if kept else "–",
                           discarded=discarded.path.name if discarded else "–"))

    def _golden_game(self) -> bool:
        """A game of the golden copy is shown: x and k exclude it from every export or allow it again."""
        return (self.info_panel is not None and self.info_panel.kind == "golden_game" and not self._questions
                and self._busy is None and self.edit_panel is None and self.keys_panel is None)

    def demote_selected(self) -> None:
        if self._golden_game():
            self.info_panel.exclude(True)
            return
        if self._golden_games_page():
            self.info_panel.lock(True)
            return
        if self._golden_page_free():
            self.golden_panel.take(False)
            return
        self._move_selected("demote")

    def promote_selected(self) -> None:
        if self._golden_game():
            self.info_panel.exclude(False)
            return
        if self._golden_games_page():
            self.info_panel.lock(False)
            return
        if self._golden_page_free():
            self.golden_panel.take(True)
            return
        self._move_selected("promote")

    def _golden_games_page(self) -> bool:
        """The games of a folder of the golden copy are shown: x and k lock and free a game there."""
        return (self.info_panel is not None and self.info_panel.kind == "golden" and not self._questions
                and self._busy is None and self.edit_panel is None)

    def confirm_delete(self) -> None:
        """F12 and Clean up...: the golden copy of the game repository is brought up to date, after one
        question; nothing in the collection is deleted. A folder on its own has no golden copy."""
        if self._golden_games_page():  # its games are read anew afterwards
            self.close_info()
        if (self._golden_page_free() or self._overview_keys_work()) and self._batch is None:
            self.build_golden()
            return
        if self.review is None or self._list_locked() or self._busy is not None:
            return
        if self.collection_root is None:
            messagebox.showinfo(tr("golden.title"), tr("golden.only_repository"), parent=self.root)
            return
        self.build_golden()

    # Long work in the background, with the progress at the bottom -------------------------------

    def _wait_for(self, work, tick=None):
        """Runs work() in a thread and returns its result, as if called directly (errors are raised here).

        Meanwhile the window keeps answering Windows, so that it never turns white ("not responding")
        or into the small stand-in Windows shows for a frozen window, but it only redraws: a shield
        takes the keyboard and the mouse, so that nothing can change behind the work.
        """
        outcome = {}

        def run() -> None:
            try:
                outcome["value"] = work()
            except BaseException as error:  # handed to the main thread below
                outcome["error"] = error

        shield = self._shield
        focus = self.root.focus_get()
        self._waiting = True
        try:
            shield.focus_set()
            shield.grab_set()  # clicks go nowhere
        except tk.TclError:
            pass  # a hidden window (the tests) cannot hold a grab; it gets no clicks either
        gc.disable()  # Tk objects must not be collected in the worker thread
        worker = threading.Thread(target=run, daemon=True)
        self._workers.append(worker)
        worker.start()
        try:
            while worker.is_alive():
                if tick is not None:
                    tick()  # in the main thread: Tk is only touched here
                self.root.update()
                worker.join(0.02)
        finally:
            self._waiting = False
            try:
                shield.grab_release()
                if focus is not None and focus.winfo_exists():
                    focus.focus_set()
            except tk.TclError:
                pass
            self._enable_gc_when_idle()
        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("value")

    def _wait_with_banner(self, text: str, work, counted: bool = False):
        """_wait_for with a red line across the top and the moving bar in the status row: the work may take a
        while, and the window shows that it is busy. counted: work(report) reports report(text, done, total),
        and the status row shows that count under the banner instead of its text again (Merkliste 88)."""
        banner = self._show_banner(text)
        self.status.set(text)  # what runs now, not the message of the work before (Merkliste 78)
        state = {}
        if counted:
            plain = work

            def work():
                return plain(lambda line, done, total: state.__setitem__("now", (line, done, total)))
        golden = self.golden_panel
        if golden is not None:
            golden.set_busy(True)
        bar = self._place_bar()
        self.root.update_idletasks()
        shown = {"text": text}

        def tick() -> None:
            if "now" not in state:
                return
            line, done, total = state.pop("now")
            shown["text"] = line
            self.status.set(line)
            if str(bar.cget("mode")) != "determinate":
                bar.stop()
                bar.configure(mode="determinate")
            bar.configure(value=done, maximum=max(total, 1))

        try:
            return self._wait_for(work, tick if counted else None)
        finally:
            bar.stop()
            self._hide_bar()
            banner.destroy()
            if self.status.get() == shown["text"]:
                self.status.set("")
            if golden is not None and golden.frame.winfo_exists():
                golden.set_busy(False)

    def _show_banner(self, text: str, background: str = "#b00020", foreground: str = "white"):
        """A line across the top of the middle, above the overview and covering nothing: red for long work
        (scan all, golden copy, export, enrich, j), blue while the overview is read, yellow for a key that
        has to wait. The caller destroys it when the work is done."""
        label = tk.Label(self.root, text=text, bg=background, fg=foreground, pady=6,
                         font=self.bold_font)
        label.pack(before=self.middle, fill="x")
        label.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width - 24, 200)))  # never cut off
        return label

    def _overview_key_waits(self) -> bool:
        """An overview key while something runs in the background: a yellow note says to wait (for some
        seconds), instead of the key doing nothing without a word."""
        if self.overview_panel is None or (self._busy is None and self._batch is None):
            return False
        if self._wait_note is None or not self._wait_note.winfo_exists():
            self._wait_note = self._show_banner(tr("overview.wait"), "#e3b341", "black")
            self.root.after(4000, self._wait_note.destroy)
        return True

    def _place_bar(self, counting: bool = False) -> ttk.Progressbar:
        """Shows the bar at the bottom, in the green row: empty for work that counts from the start, else moving."""
        bar = self.bottom_progress
        bar.stop()
        bar.configure(mode="determinate" if counting else "indeterminate", value=0, maximum=1 if counting else 100)
        self._bar_on = True
        self._fit_folder_text()  # the text of the status comes first, then the bar, then the folder
        bar.lift()
        if not counting:
            bar.start(15)
        return bar

    _BAR_ROOM = 160  # pixels the bar would like to have

    def _fit_bar(self) -> None:
        """The bar takes what the status text leaves; it never covers the text and goes where it finds no room
        (Merkliste 236)."""
        if not self._bar_on:
            return
        bar, width = self.bottom_progress, self.status_label.winfo_width()
        if width <= 1:  # not drawn yet
            bar.place(in_=self.status_label, relx=1.0, rely=0.5, relwidth=0.3, width="", anchor="e", x=-12)
            return
        room = min(width * 3 // 10, width - tkfont.nametofont("TkDefaultFont").measure(self.status.get()) - 44)
        if room < 60:
            bar.place_forget()
        else:
            bar.place(in_=self.status_label, relx=1.0, rely=0.5, relwidth="", width=room, anchor="e", x=-12)

    def _hide_bar(self) -> None:
        self._bar_on = False
        self.bottom_progress.place_forget()
        self._fit_folder_text()

    def _in_background(self, work, finished, writing: bool = False, banner: str | None = None) -> None:
        """Runs work(report) in a thread, so that the window keeps answering and redrawing.

        report(text, done, total) shows the progress at the bottom, in the green row, with a bar.
        finished(result, error) follows in the main thread. writing: files are moved or deleted, so
        the window cannot be closed meanwhile. banner: a red line across the top of the middle while it
        runs (Enrich: it can take hours). Tk is only touched here, never in the thread.
        """
        answer, state = queue.Queue(), {}
        banner_label = self._show_banner(banner) if banner else None
        if banner:
            self.status.set(banner)  # what runs now, not the message of the work before (Merkliste 78)
        self._busy = "writing" if writing else "reading"
        watch = self._watch
        if watch is not None:  # looks after the devices: not beside other work
            watch.cancel()
        panel = self.overview_panel
        widgets = list(panel.buttons) if panel is not None else []
        for widget in widgets:
            widget.state(["disabled"])
        golden = self.golden_panel  # its profile's choice and buttons too (Merkliste 38)
        if golden is not None:
            golden.set_busy(True)
        self._refresh_locks()  # Folder... too
        bar = self._place_bar()  # moves until the first figures arrive

        def report(text: str, done: int, total: int) -> None:
            state["now"] = (text, done, total)

        def run() -> None:
            try:
                if watch is not None:
                    watch.stop()  # no file is open any more when something is written
                answer.put((work(report), None))
            except Exception as error:  # every error must reach the window
                answer.put((None, str(error) or type(error).__name__))

        def poll() -> None:
            try:
                result, error = answer.get_nowait()
            except queue.Empty:
                if "now" in state:
                    text, done, total = state["now"]
                    self.status.set(text)
                    if str(bar.cget("mode")) != "determinate":
                        bar.stop()
                        bar.configure(mode="determinate")
                    bar.configure(value=done, maximum=max(total, 1))
                self.root.after(100, poll)
                return
            self._busy = None
            bar.stop()
            self._hide_bar()
            if banner_label is not None:
                banner_label.destroy()
            for widget in widgets:
                if widget.winfo_exists():
                    widget.state(["!disabled"])
            if golden is not None and golden.frame.winfo_exists():
                golden.set_busy(False)
            self._refresh_locks()
            self._enable_gc_when_idle()
            if banner and self.status.get() == banner:
                self.status.set("")
            finished(result, error)
            panel = self.golden_panel
            if panel is not None and panel.devices and self._busy is None:
                panel.check(None if writing else "")

        gc.disable()  # as for the analysis: Tk objects must not be collected in the worker thread
        worker = threading.Thread(target=run, daemon=True)
        self._workers.append(worker)
        worker.start()
        self.root.after(100, poll)

    def build_golden(self) -> None:
        """Plans the golden copy in the background, asks once, then copies; the collection is only read."""
        from workbench_golden import golden_plan, golden_progress, run_golden

        root = self.collection_root
        title = tr("golden.title")
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("window.analysis_failed_title"), str(error), parent=self.root)
            return

        def back() -> None:
            if self.golden_panel is not None:  # pressed on its page: that stays (Merkliste 247)
                self._read_golden_page()
            elif self.overview_panel is not None or self.review is None:
                self.show_overview()

        def planned(plan, error) -> None:
            self.status.set("")
            if error is not None or plan.problem:
                messagebox.showerror(title, error or plan.problem, parent=self.root)
                back()
                return
            if not plan.has_work():
                messagebox.showinfo(title, "\n\n".join([tr("golden.nothing"), *plan.left_alone()]), parent=self.root)
                back()
                return
            if not messagebox.askyesno(title, plan.message(), parent=self.root):
                back()
                return
            self._overview_rows = None  # every platform may change: the overview is computed anew
            self._in_background(lambda report: run_golden(plan, report),
                                lambda outcome, error: built(plan, outcome, error), writing=True,
                                banner=tr("golden.patience"))

        def built(plan, outcome, error) -> None:
            if error is not None or outcome.errors:
                self.had_errors = True
                messagebox.showwarning(title, error or outcome.message(plan), parent=self.root)
            else:
                messagebox.showinfo(title, outcome.message(plan), parent=self.root)
            back()
            self.status.set(tr("golden.done", copied=outcome.copied if outcome else 0,  # reading anew says something too
                               written=outcome.written if outcome else 0, deleted=outcome.deleted if outcome else 0,
                               golden=str(plan.golden)).split("\n")[0])

        self._in_background(lambda report: golden_plan(root, config, scan=True, **golden_progress(report)), planned,
                            banner=tr("golden.patience"))

    def _read_golden_page(self) -> None:
        """The golden copy's page and the overview behind it with new numbers, both where they are: the same
        folder and the same profile chosen."""
        from workbench_db import overview
        from workbench_golden import golden_overview

        panel, root = self.golden_panel, self.collection_root
        self._overview_rows = None
        note = self._show_banner(tr("overview.loading"), "#1f6feb")

        def read():
            rows = overview(root, self.config_loader())
            states = {row.folder: row.golden for row in rows if getattr(row, "golden", None)}
            return rows, workbench_way.way_facts(root), golden_overview(root, states)

        try:
            rows, self._way_facts, golden = self._wait_for(read)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("window.analysis_failed_title"), str(error), parent=self.root)
            return
        finally:
            note.destroy()
        self._overview_rows = (root, rows)
        if self.overview_panel is not None:
            self.overview_panel.set_rows(rows)
        self._overview_status = ""
        panel.set_rows(golden)
        self._refresh_way()

    def _merge_key(self) -> None:
        """j or Merge... in the overview: first on the platform to merge, then on the target."""
        if not self._overview_keys_work() or self._batch is not None:
            return
        if self._merge_source is None and len(self.overview_panel.selected_rows()) > 1:
            self._integrate_several(self.overview_panel.selected_rows())
            return
        folder = self.overview_panel.selected()
        if folder is None:
            return
        if getattr(self.overview_panel.rows.get(folder), "unassignable", False):
            from workbench_distribute import list_file

            self.status.set(tr("overview.unassignable_locked", folder=folder, file=list_file(self.collection_root)))
            return  # Merkliste 91: nothing to change
        if self._merge_source is None and getattr(self.overview_panel.rows.get(folder), "parent", None):
            self._integrate(folder)  # a collection subfolder: into its platform, or left out again
            return
        if self._merge_source is None:
            row = self.overview_panel.rows.get(folder)
            if getattr(row, "merged_into", None):  # j on a folder that goes into another: taken back
                from workbench_db import unplan_merge

                target = unplan_merge(self.collection_root, folder)
                self.show_overview()
                self.overview_panel.select(folder)
                self.status.set(tr("merge.taken_back", source=folder, target=target))
                return
            if row is not None and row.system is None and not row.golden_name:
                self._distribute(folder)  # a mixed folder is spread (Merkliste 68), any other one merged
                return
            self._merge_source = folder
            self.status.set(tr("merge.choose_target", source=folder))
            return
        source, self._merge_source = self._merge_source, None
        self.merge_platforms(source, folder)

    def _distribute(self, folder: str) -> None:
        """j on a folder of no known system: a mixed folder (Merkliste 68) is spread over the platforms after a
        question with what goes where and what stays out, a spread one taken back; any other folder is the
        first of a merge, as always. Looking into its ZIPs takes a moment on a NAS: in the background."""
        from workbench_distribute import check, question, spread, take_back

        root = self.collection_root

        def checked(result, error) -> None:
            if error is not None:
                self.had_errors = True
                messagebox.showerror(tr("distribute.title"), str(error), parent=self.root)
                return
            state, found = result
            if state is None:
                self._merge_source = folder
                self.status.set(tr("merge.choose_target", source=folder))
                return
            if state == "distributed":
                if messagebox.askyesno(tr("distribute.title"), tr("distribute.take_back", folder=folder),
                                       parent=self.root):
                    take_back(root, folder)
                    self.show_overview()
                    self.overview_panel.select(folder)
                    self.status.set(tr("distribute.taken_back", folder=folder))
                return
            if not messagebox.askyesno(tr("distribute.title"), question(root, folder, found), parent=self.root):
                return
            count, out, path = spread(root, folder)
            self.show_overview()
            self.overview_panel.select(folder)
            self.status.set(tr("distribute.done", folder=folder, count=count, out=out, file=path))

        self._in_background(lambda report: (report(tr("distribute.checking", folder=folder), 0, 0),
                                            check(root, folder))[1], checked)

    def _integrate_several(self, chosen) -> None:
        """j on several rows (Merkliste 272): the subfolders not integrated yet go into their platforms, after one
        question; every other row stays as it is, so that nothing is taken back by mistake."""
        from workbench_db import can_be_integrated, integrate_subfolders, shown_key

        rows, root, title = self.overview_panel.rows, self.collection_root, tr("subfolder.many_title")
        folders = [row for row in chosen if row in rows and can_be_integrated(rows[row])]
        if not folders:
            self.status.set(tr("subfolder.many_none"))
            return
        listed = [shown_key(folder) for folder in folders[:15]]
        if len(folders) > len(listed):
            listed.append(tr("subfolder.many_more", count=len(folders) - len(listed)))
        message = tr("subfolder.many", count=len(folders), folders="\n".join(listed))
        if len(chosen) > len(folders):
            message += "\n\n" + tr("subfolder.many_other", count=len(chosen) - len(folders))
        if not messagebox.askyesno(title, message, parent=self.root):
            return

        def done(result, error) -> None:
            integrated, failed = result if error is None else ([], [])
            self.show_overview()
            self.overview_panel.select(folders[0])
            self.status.set(tr("subfolder.many_done", count=len(integrated)))
            if error is not None or failed:
                self.had_errors = True
                messagebox.showerror(title, str(error) if error is not None else tr(
                    "subfolder.many_failed", folders="\n".join(f"{shown_key(key)}: {why}" for key, why in failed)),
                                     parent=self.root)

        self._in_background(lambda report: integrate_subfolders(root, folders, lambda folder, ready, total: report(
            tr("subfolder.scanning", folder=folder, done=ready, total=total), ready, total)), done, banner=title)

    def _integrate(self, folder: str) -> None:
        """j on a collection subfolder: it goes into its platform and is scanned (in the background), or it is
        left out of the golden copy again."""
        from workbench_db import integrate_subfolder

        root = self.collection_root

        def done(target, error) -> None:
            if error is not None:
                self.had_errors = True
                messagebox.showerror(tr("merge.title"), error, parent=self.root)
                return
            self.show_overview()
            self.overview_panel.select(folder)
            self.status.set(tr("subfolder.integrated", folder=folder, target=target) if target
                            else tr("subfolder.left_out", folder=folder))

        joining = self.overview_panel.rows[folder].merged_into is None  # integrated now: scanned, which takes a while
        self._in_background(lambda report: integrate_subfolder(root, folder, lambda done, total: report(
            tr("subfolder.scanning", folder=folder, done=done, total=total), done, total)), done,
            banner=tr("subfolder.patience", folder=folder) if joining else None)

    def _system_key(self) -> None:
        """t in the overview: which system the highlighted platform holds, by hand."""
        from workbench_db import assign_system

        if self._filter_place() == "list":
            self.swap_selected()
            return
        if self._golden_games_page() or self._golden_game():
            self.other_version()
            return
        if not self._overview_keys_work() or self._batch is not None:
            return
        folder = self.overview_panel.selected()
        if folder is None:
            return
        self._merge_source = None
        row = self.overview_panel.rows[folder]
        if getattr(row, "parent", None):
            self.status.set(tr("subfolder.only_j", folder=folder))
            return
        now = getattr(row, "system", None) or tr("system.none")
        ok, name = self.ask("question", tr("system.title"), tr("system.prompt", platform=folder, now=now),
                            (("dialog.ok", True), ("settings.cancel", False)), True,
                            text=row.system if getattr(row, "system_by_hand", False) else "")
        if not ok or name is None:
            return
        new_row, message = assign_system(self.collection_root, folder, name, self.config_loader())
        if new_row is None:
            messagebox.showinfo(tr("system.title"), message, parent=self.root)
            return
        self.overview_panel.rows[folder] = new_row
        self.overview_panel._fill()
        self.status.set(message)

    def _export_key(self) -> None:
        """b on the golden copy's page and on that of its games: exports the profile chosen. Elsewhere nothing is
        exported (167)."""
        if self._golden_games_page() and self.golden_panel is not None:
            self.close_info()
        if self._golden_page_free():
            self.export_profile()

    def export_to(self, backend: str, asked: bool = False, profile=None, checked: bool = False) -> None:
        """The dry run in the background, one question with its result, then the copies into Targets. A
        golden copy that is missing or out of date is offered to be updated first, and before that a check of the
        games against the lists, for a device that gets only verified ones (P1; checked: asked already)."""
        from workbench_dat import DEVICE_CHOICES, check_work, device_plan, device_question
        from workbench_cards import OTHER, UNKNOWN
        from workbench_export import (ExportNow, card_of, card_question, card_refusal, clear_and_export, export_plan,
                                      foreign_choices, foreign_text, other_choices, others_question, others_suffice, run_export)
        from workbench_golden import golden_plan, run_golden

        root, title = self.collection_root, tr("export.title")
        if root is None or self.overview_panel is None:
            return
        try:
            config = self.config_loader()
        except (OSError, ValueError) as error:
            messagebox.showerror(title, str(error), parent=self.root)
            return

        def planned(plan, error) -> None:
            self.status.set("")
            if error is not None or plan.problem:
                messagebox.showerror(title, error or plan.problem, parent=self.root)
                return
            if not checked and plan.selection is not None and plan.selection.not_checked:
                check = self._wait_for(lambda: device_plan(root, plan.selection))
                answer = self.ask("question", title, device_question(check, plan.selection), DEVICE_CHOICES,
                                  "check") if check.tasks else "go"
                if answer is None:
                    self.status.set(tr("export.cancelled"))
                    return
                if answer == "check":  # what it finds may change the golden copy too
                    self._overview_rows = None
                    self._in_background(check_work(check, None, self.config_loader),
                                        lambda _outcome, error: self.export_to(backend, asked, profile, checked=True)
                                        if error is None
                                        else messagebox.showerror(title, error, parent=self.root),
                                        banner=tr("export.checking_games"))
                    return
            if plan.outdated and not asked:
                answer = self.ask("question", title, tr("export.outdated", count=len(plan.outdated),
                                                        folders=", ".join(_shown_key(key) for key in plan.outdated)),
                                  (("export.update_first", "update"), ("export.as_it_is", "go"),
                                   ("settings.cancel", None)), "update")
                if answer is None:
                    self.status.set(tr("export.cancelled"))
                    return
                if answer == "update":
                    self._overview_rows = None  # every platform may change: the overview is computed anew
                    self._in_background(lambda report: run_golden(golden_plan(root, config, scan=True), report),
                                        lambda _outcome, error: self.export_to(backend, asked=True, profile=profile,
                                                                               checked=True)
                                        if error is None
                                        else messagebox.showerror(title, error, parent=self.root), writing=True,
                                        banner=tr("golden.patience"))
                    return
            if plan.nothing:
                messagebox.showinfo(title, tr("export.nothing") + "\n\n" + plan.message(), parent=self.root)
                return
            others = []
            if plan.foreign or plan.clear_others:  # games no export of the profile put there (Merkliste 35)
                answer = self.ask("warning", title, plan.message(), foreign_choices(plan), None)
                if answer == "others":  # which folders of other platforms are emptied (Merkliste 129)
                    answer = "clear"
                    while not others_suffice(plan, others):
                        go, ticked = self.ask("warning", title, others_question(plan, others),
                                              (("export.others_next", True), ("settings.cancel", False)), True,
                                              choices=other_choices(plan, others))
                        others = [name for (name, _size), tick in zip(plan.others, ticked) if tick]
                        if not go:
                            answer = None
                            break
                if answer == "clear" and not self.ask(
                        "warning", title, tr("export.clear_confirm", target=str(plan.target),
                                             folders=foreign_text(plan, others)),
                        (("export.clear_go", True), ("settings.cancel", False)), False):
                    answer = None
            else:
                answer = "go" if self.ask("question", title, plan.message(),
                                          (("export.go", True), ("settings.cancel", False)), False) else None
            if answer == "go" and plan.removes_many and not self.ask(  # Merkliste 264
                    "warning", title, plan.removal_question(),
                    (("export.many_go", True), ("settings.cancel", False)), False):
                answer = None
            if answer is None:
                self.status.set(tr("export.cancelled"))
                return
            now = ExportNow(profile.name if profile is not None else title)
            panel, line = self.golden_panel, tr("export.updating", name=now.name)
            if isinstance(panel, DevicesPanel):
                panel.follow(now)
            self.status.set(line)  # how far it is stands on the page (Merkliste 287)

            def short(report):
                return lambda _text, done, total: report(line, done, total)

            if answer == "clear":
                self._in_background(
                    lambda report: clear_and_export(plan, root, config, profile, short(report), others, now),
                    lambda result, error: done(*(result if error is None else (plan, None)), error), writing=True)
                return
            self._in_background(lambda report: run_export(plan, short(report), now),
                                lambda outcome, error: done(plan, outcome, error), writing=True)

        def done(plan, outcome, error) -> None:
            panel = self.golden_panel
            if isinstance(panel, DevicesPanel):
                panel.follow(panel.now if error is None else None)
            if error is not None:
                self.status.set("")
                self.had_errors = True
                messagebox.showerror(title, error, parent=self.root)
            else:
                message = outcome.message(plan)
                if outcome.errors:
                    self.had_errors = True
                    messagebox.showwarning(title, message, parent=self.root)
                else:
                    messagebox.showinfo(title, message, parent=self.root)
                self.status.set(message.split("\n")[0])

        def looked(card, error) -> None:
            """Whose card is in, before the dry run, which can take minutes (Merkliste 264)."""
            self.status.set("")
            if error is not None:
                messagebox.showerror(title, error, parent=self.root)
                return
            if card is not None and card.state == OTHER:  # no question: a refusal (Merkliste 299)
                messagebox.showwarning(title, card_refusal(card, profile), parent=self.root)
                self.status.set(tr("export.cancelled"))
                return
            claim = None
            if card is not None and card.state == UNKNOWN:
                text, buttons = card_question(card, profile)
                claim = self.ask("warning", title, text, buttons, None)
                if claim is None:
                    self.status.set(tr("export.cancelled"))
                    return
            self._in_background(lambda report: export_plan(root, backend, config, report, profile=profile, claim=claim),
                                planned, banner=tr("export.dry_run"))  # nothing copied yet (Merkliste 36)

        self._in_background(lambda report: card_of(root, profile) if profile is not None else None, looked,
                            banner=tr("export.dry_run"))

    def _normalize_key(self) -> None:
        """v in the overview: plans that the folders of one system go into one (genesis and md into megadrive),
        after one question with a check box per folder. The collection is not changed."""
        from workbench_db import normalize_plan, run_normalize

        if not self._overview_keys_work() or self._batch is not None or self._busy is not None:
            return
        self._merge_source = None
        root, config, title = self.collection_root, self.config_loader(), tr("normalize.title")

        def planned(plan, error) -> None:
            self.status.set("")
            if error is not None:
                messagebox.showerror(title, error, parent=self.root)
                return
            if not plan.steps:
                messagebox.showinfo(title, tr("normalize.nothing"), parent=self.root)
                return
            go, ticked = self.ask("question", title, plan.message(), (("normalize.go", True), ("settings.cancel", False)),
                                  True, choices=plan.choices())
            if not go or not any(ticked):
                self.status.set(tr("normalize.cancelled"))
                return
            done = run_normalize(plan, ticked)
            self.show_overview()
            self.status.set(tr("normalize.done", merged=len(done)))

        self.status.set(tr("normalize.checking"))
        self._in_background(lambda report: normalize_plan(root, config), planned)

    def _rename_key(self) -> None:
        """F2 or More in the overview: the name a folder without a known system gets in the golden copy.
        Only planned; an empty name takes it back. The collection is not changed."""
        from workbench_db import plan_name

        if self._golden_games_page():  # a game of the golden copy: the name of its file there (Merkliste 94)
            self.info_panel.rename_file()
            return
        if not self._overview_keys_work() or self._batch is not None:
            return
        old = self.overview_panel.selected()
        if old is None:
            return
        self._merge_source = None
        title = tr("rename.title")
        row = self.overview_panel.rows.get(old)
        if getattr(row, "parent", None):
            self.status.set(tr("subfolder.only_j", folder=old))
            return
        if getattr(row, "system", None):
            messagebox.showinfo(title, tr("rename.has_system", folder=old, system=row.system), parent=self.root)
            return
        now = getattr(row, "golden_name", None) or old
        ok, new = self.ask("question", title, tr("rename.prompt", old=old),
                           (("dialog.ok", True), ("settings.cancel", False)), True, text=now)
        if not ok or new is None or new.strip() == now:
            self.status.set(tr("rename.cancelled"))
            return
        problem = plan_name(self.collection_root, old, new, self.config_loader())
        if problem:
            messagebox.showinfo(title, problem, parent=self.root)
            return
        self.show_overview()
        self.overview_panel.select(old)
        new = new.strip()
        self.status.set(tr("rename.planned", old=old, new=new) if new and new != old else
                        tr("rename.taken_back", old=old))

    def _sources_key(self) -> None:
        """Collections... in the overview (Merkliste 50): includes another roms folder in the own collection,
        only in the database, or takes one out again. Its folders are only read."""
        from workbench_db import Collection, listed_sources

        if not self._overview_keys_work() or self._batch is not None:
            return
        title = tr("sources.title")
        with Collection(self.collection_root) as collection:
            sources, listed = listed_sources(collection)
        buttons = [("sources.add", "add")] + ([("sources.remove", "remove")] if sources else [])
        choice = self.ask("question", title, tr("sources.intro", list=listed), [*buttons, ("settings.cancel", None)],
                          "add")
        if choice == "add":  # the program's own folder choice, as everywhere (Merkliste 67)
            self.close_overview()
            self._choosing_source = True
            panel = self.folder_panel = FolderPanel(self, self.collection_root.parent)
            self._show_panel(panel.frame)
            self.status.set(tr("sources.choose"))
            panel.tree.focus_set()
        elif choice == "remove":
            self.remove_source([name for name, _folder in sources])

    def add_source(self, folder: Path) -> None:
        """The folder chosen for Collections... > Add: its short name and kind, then it is included."""
        from workbench_db import METADATA, Collection

        title = tr("sources.title")
        ok, name = self.ask("question", title, tr("sources.name_prompt", folder=folder),
                            (("dialog.ok", True), ("settings.cancel", False)), True, text=folder.name)
        if not ok:
            return
        kind = self.ask("question", title, tr("sources.kind_prompt", name=(name or "").strip()),
                        (("sources.kind_whole", "whole"), ("sources.kind_metadata", METADATA),
                         ("settings.cancel", None)), "whole")
        if kind is None:
            return
        try:
            with Collection(self.collection_root) as collection:
                collection.add_source(name, folder, kind)
        except ValueError as error:
            messagebox.showinfo(title, str(error), parent=self.root)
            return
        self.show_overview()
        self.status.set(tr("sources.added_metadata" if kind == METADATA else "sources.added", name=name.strip()))

    def remove_source(self, names: list[str]) -> None:
        """Collections... > Remove: one for its information and media asks whether what it filled stays
        (Merkliste 69)."""
        from workbench_db import Collection

        title = tr("sources.title")
        ok, name = self.ask("question", title, tr("sources.remove_prompt"),
                            (("dialog.ok", True), ("settings.cancel", False)), True, text=names[0])
        name = (name or "").strip()
        if not ok or not name:
            return
        if name not in names:
            messagebox.showinfo(title, tr("sources.unknown", name=name), parent=self.root)
            return
        with Collection(self.collection_root) as collection:
            donor = name in dict(collection.donors())
        if donor:
            keep = self.ask("warning", title, tr("sources.remove_donor", name=name),
                            (("sources.remove_keep", True), ("sources.remove_take_back", False),
                             ("settings.cancel", None)), True)
            if keep is None:
                return
        else:
            keep = False
            if not self.ask("warning", title, tr("sources.remove_confirm", name=name),
                            (("sources.remove", True), ("settings.cancel", False)), False):
                return
        with Collection(self.collection_root) as collection:
            count = collection.remove_source(name, keep=keep)
        self.show_overview()
        self.status.set(tr("sources.removed_kept" if keep else "sources.removed", name=name, count=count))

    def merge_platforms(self, source: str, target: str) -> None:
        """j on the target: plans that source goes into target in the golden copy; both are analysed as one
        platform from now on. The collection is not changed; j on source takes it back."""
        from workbench_db import plan_merge

        problem = plan_merge(self.collection_root, source, target)
        if problem:
            messagebox.showinfo(tr("merge.title"), problem, parent=self.root)
            return
        self.show_overview()
        self.overview_panel.select(target)
        self.status.set(tr("merge.planned", source=source, target=target))

    def toggle_settings(self) -> str:
        """Settings... and s open the settings in place of the list, and a second time close them."""
        if self._questions or self.folder_panel is not None:
            pass  # A question or the folder choice is open: it must be finished first.
        elif self.settings_panel is not None:
            self.close_settings()
        else:
            self.open_settings()
        return "break"

    def open_settings(self) -> None:
        """In a platform its settings; in the overview the general ones, for all platforms (Merkliste 102),
        and closing them brings the overview back."""
        if self.config_file is None or self.settings_panel is not None:
            return
        from_overview = self.overview_panel is not None
        if from_overview:
            if not self._overview_keys_work():
                return  # something runs, or lies on top of the overview
            self.close_overview()
        try:
            panel = SettingsPanel(self)
        except ValueError as error:
            # A broken file is not overwritten: It may contain entries the settings do not know.
            messagebox.showerror(tr("settings.error_title"), str(error), parent=self.root)
            if from_overview:
                self.show_overview()
            return
        self.settings_panel = panel
        self._settings_from_overview = from_overview
        self._show_panel(panel.frame)

    def close_settings(self) -> None:
        """Brings the file list back, as it was."""
        if self.settings_panel is None:
            return
        self.settings_panel.frame.destroy()
        self.settings_panel = None
        self._hide_panel()
        if self._settings_from_overview:  # opened in the overview: back there (Merkliste 102)
            self._settings_from_overview = False
            self.show_overview()
        elif self._reopen_list:
            self.start_analysis()
        self._reopen_list = False

    def settings_platform(self) -> tuple[Path | None, str | None]:
        """(roms folder, platform) while a platform of a collection is open; else (None, None)."""
        root, directory = self.collection_root, self.directory
        if root is not None and directory is not None and directory != root and directory.parent == root:
            return root, directory.name
        return None, None

    def save_settings(self, panel: SettingsPanel) -> None:
        """Writes the settings; new rules (priority, tags, ZIP or plain) take effect at once through a new analysis."""
        from workbench_db import save_settings_for

        language, regions, tags = panel.language_code(), panel.region_list(), panel.tag_list()
        prefer_zip, prefer_played = panel.prefers_zip(), panel.prefers_played()
        own = panel.own.get()
        before = panel.values
        rules_changed = (regions != before["region_priority"] or tags != before["delete_tags"]
                         or prefer_zip != before["prefer_zip"] or prefer_played != before["prefer_played"]
                         or own != panel.own_before)
        if rules_changed:
            self._overview_rows = None  # other rules: every platform's numbers change
        if rules_changed and not self._may_discard_changes(tr("settings.discard")):
            return
        try:
            save_settings_for(self.config_file, panel.root_folder, panel.platform, own, language, regions, tags,
                              prefer_zip, prefer_played)
        except (OSError, ValueError) as error:
            messagebox.showerror(tr("settings.error_title"), str(error), parent=self.root)
            return
        from_overview = self._settings_from_overview
        self.close_settings()  # from the overview: the overview again, computed anew when the rules changed
        if language != before["language"]:
            messagebox.showinfo(tr("settings.restart_title"), tr("settings.language_hint"), parent=self.root)
        if rules_changed and not from_overview:
            self.start_analysis()

    def close(self) -> None:
        if self._questions:
            self._answer(self._questions[-1][3])  # The X of the window answers an open question like Esc.
            return
        if self._busy == "writing":  # files are being moved or deleted: closing would leave half a job
            self.status.set(tr("window.busy_writing"))
            return
        if self._waiting:  # a few seconds of reading (the overview, say): closing would pull the window away
            return
        if self._may_discard_changes(tr("window.discard_close")):
            if self.config_loader is not None:  # the roms folder in use opens again at the next start
                from workbench_db import remember_folder

                remember_folder(self.settings_path, self.collection_root, self.directory)
            self.root.destroy()

    def ask(self, kind: str, title: str, message: str, buttons, default, text: str | None = None,
            choices=None) -> object:
        """Shows a question or message in place of the list and waits for the answer.

        buttons: (text key, value) pairs. Enter chooses default, Esc the last button. Meanwhile the list
        and its commands are locked, so that nothing changes behind the question.
        text: a field below the message with this text; the answer is then (value, the field's text).
        choices: check boxes below the message, [(text, possible)] or [(text, possible, ticked)], without
        ticked ticked where possible; the answer is then (value, [ticked]). Many of them scroll.
        """
        colors = {"warning": _RED, "error": _RED, "question": _GREEN, "info": _GREEN}
        frame = ttk.Frame(self.middle, padding=32)
        frame.columnconfigure(1, weight=1)
        dot = tk.Canvas(frame, width=22, height=22, background=_BLACK, highlightthickness=0)
        dot.create_oval(2, 2, 20, 20, fill=colors.get(kind, _GREEN), outline="")
        dot.grid(row=0, column=0, sticky="nw", padx=(0, 12), pady=(4, 0))
        ttk.Label(frame, text=title, font=self.bold_font).grid(row=0, column=1, sticky="w")
        # A long text, or one above check boxes, scrolls: the check boxes and buttons below must stay visible.
        if message.count("\n") >= _LONG_QUESTION_LINES or (choices and message.count("\n") >= 4):
            # A long text (the dry run of enriching, say) scrolls, so that the buttons stay visible below it.
            box = ttk.Frame(frame)
            box.grid(row=1, column=1, sticky="nsew", pady=(12, 24))
            box.columnconfigure(0, weight=1)
            box.rowconfigure(0, weight=1)
            frame.rowconfigure(1, weight=1)
            body = tk.Text(box, wrap="word", background=_BLACK, foreground="#ffffff", relief="flat",
                           highlightthickness=0, font=tkfont.nametofont("TkDefaultFont"), height=8)
            scrollbar = ttk.Scrollbar(box, orient="vertical", command=body.yview)
            body.configure(yscrollcommand=scrollbar.set)
            body.insert("1.0", message)
            body.configure(state="disabled")
            body.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")
        else:
            body = ttk.Label(frame, text=message, justify="left")
            body.grid(row=1, column=1, sticky="ew", pady=(12, 24))
            frame.bind("<Configure>", lambda event: body.configure(wraplength=max(event.width - 120, 200)))
        answer = tk.IntVar(self.root, -1)
        values = [value for _key, value in buttons]
        default_index = values.index(default) if default in values else 0
        field = None
        if text is not None:
            field_text = tk.StringVar(frame, text)
            field = ttk.Entry(frame, textvariable=field_text, width=40)
            # Without the window's bindtag: an x or k typed here is a letter, not a key of the list.
            field.bindtags((str(field), field.winfo_class(), "all"))
            field.bind("<Return>", lambda _event: answer.set(default_index) or "break")
            field.bind("<KP_Enter>", lambda _event: answer.set(default_index) or "break")
            field.bind("<Escape>", lambda _event: answer.set(len(values) - 1) or "break")
            field.grid(row=2, column=1, sticky="w", pady=(0, 24))
        ticks = []
        if choices:
            if len(choices) > _MANY_CHOICES:
                area = _ScrollArea(frame)
                area.grid(row=2, column=1, sticky="nsew", pady=(0, 24))
                frame.rowconfigure(2, weight=1)
                boxes = area.inner
            else:
                area, boxes = None, ttk.Frame(frame)
                boxes.grid(row=2, column=1, sticky="w", pady=(0, 24))
            for choice_text, possible, *ticked in choices:
                tick = tk.BooleanVar(frame, ticked[0] if ticked else possible)
                box = ttk.Checkbutton(boxes, text=choice_text, variable=tick)
                if not possible:
                    box.state(["disabled"])
                box.pack(anchor="w", pady=2)
                box.bind("<Return>", lambda _event: answer.set(default_index) or "break")
                ticks.append(tick)
            if area is not None:
                area.watch()
        row = ttk.Frame(frame)
        row.grid(row=3, column=1, sticky="w")
        widgets = []
        from translations import label

        for index, (key, _value) in enumerate(buttons):
            button = ttk.Button(row, text=label(key), command=lambda index=index: answer.set(index))
            button.pack(side="left", padx=(0, 8))
            # "break": Enter answers the question and must not also reach the window's Enter (execute).
            button.bind("<Return>", lambda _event, index=index: answer.set(index) or "break")
            widgets.append(button)
        self._questions.append((frame, answer, values, len(values) - 1))
        frame.place(in_=self.middle, relx=0, rely=0, relwidth=1, relheight=1)
        frame.lift()
        self._refresh_locks()
        if field is not None:
            field.focus_set()
            field.select_range(0, "end")
            field.icursor("end")
        else:
            widgets[default_index].focus_set()
        try:
            self.root.wait_variable(answer)
            chosen = answer.get()
            typed = field.get() if field is not None else None
            ticked = [tick.get() for tick in ticks]
        except tk.TclError:  # The window was destroyed meanwhile.
            if choices:
                return values[-1], [False] * len(choices)
            return values[-1] if text is None else (values[-1], None)
        self._questions.pop()
        frame.destroy()
        self._refresh_locks()
        if not self._questions:
            self._focus_after_question()
        value = values[chosen] if 0 <= chosen < len(values) else values[-1]
        if choices:  # Cancel ticks nothing
            return value, ticked if value else [False] * len(choices)
        return value if text is None else (value, typed)

    def _answer(self, index: int) -> None:
        if self._questions:
            self._questions[-1][1].set(index)

    def _focus_after_question(self) -> None:
        if self.dat_panel is not None:
            self.dat_panel.tree.focus_set()
        elif self.folder_panel is not None:
            self.folder_panel.focus()
        elif self.settings_panel is not None:
            self.settings_panel.frame.focus_set()
        else:
            self.tree.focus_set()

    def _golden_busy(self) -> bool:
        """The golden copy's page while the program works for it (a profile's games are chosen, the export's dry
        run, the export): Esc, g, q and Back do nothing until it is done (Merkliste 37)."""
        return self.golden_panel is not None and (self._busy is not None or self._waiting)

    def _on_escape(self) -> None:
        if self._questions:
            self._answer(self._questions[-1][3])
        elif self._golden_busy():
            return
        elif self.dat_panel is not None:
            self.close_dat()
        elif self._merge_source is not None and self._overview_keys_work():
            self._merge_source = None
            self.status.set(tr("merge.cancelled"))
        elif self._filter_place() is not None and self._filter_text().get():
            self.leave_search(clear=True)  # first the search, then the filters, then back or close
        elif self._filter_place() is not None and self.filters[self._filter_place()]:
            self.clear_filters()
        elif self.keys_panel is not None:
            self.close_keys()
        elif self.edit_panel is not None:
            self.close_edit()
        elif self.info_panel is not None:
            self.leave_info()
        elif self.profile_form is not None:
            self.leave_profile_form()
        elif self.golden_panel is not None:
            self.close_golden()
        elif self.folder_panel is not None:
            self.folder_panel.close()
        elif self.settings_panel is not None:
            self.close_settings()
        elif self.collection_root is not None and self.overview_panel is None:
            self.back_to_overview()  # a platform of a collection: back to the overview; Esc there closes
        else:
            self.close()

    def _list_locked(self) -> bool:
        """The list is hidden behind the settings, the folder choice or a question: nothing may change it."""
        return (self.settings_panel is not None or self.folder_panel is not None or self.overview_panel is not None
                or self.keys_panel is not None or self.info_panel is not None or self.edit_panel is not None
                or bool(self._questions))

    def _refresh_locks(self) -> None:
        locked = self._list_locked()
        for widget in self._list_controls:
            widget.state(["disabled"] if locked else ["!disabled"])
        self._refresh_filter()
        self.more_button.state(["disabled"] if self._questions else ["!disabled"])
        self._refresh_frame()

    def offer_menu_entry(self) -> None:
        """The AppImage asks once whether it may put itself into the desktop's menu (Merkliste 188); an entry that
        starts another file (moved, or an older version) is set to this one."""
        import workbench_menu

        program = workbench_menu.appimage()
        if program is None:
            return
        if workbench_menu.follow():
            self.status.set(tr("menu.followed", file=program))
        elif workbench_menu.entered() is None and not load_menu_asked(self.settings_path):
            yes = messagebox.askyesno(tr("menu.title"), tr("menu.question", file=program), parent=self.root)
            save_menu_asked(self.settings_path)
            if yes:
                try:
                    workbench_menu.add_entry()
                except OSError as error:
                    messagebox.showerror(tr("menu.title"), str(error), parent=self.root)
                else:
                    self.status.set(tr("menu.done"))

    def run(self) -> int:
        self.root.after(800, self.offer_menu_entry)
        directory = self.directory
        if directory is None and self.practice is not None:
            self.status.set(tr("window.choose_folder_status"))
            self.root.after(100, self.ask_practice_place if self.practice == Path() else self.begin_practice)
            self.root.mainloop()
            return 1 if self.had_errors else 0
        if directory is None and self.config_loader is not None:
            from workbench_db import start_folder

            directory = start_folder(load_last_collection(self.settings_path))  # a platform: its collection
        if directory is None:
            self.status.set(tr("window.choose_folder_status"))
            self.root.after(100, self.choose_directory)
        else:
            self._starting = True
            self.open_folder(directory)
            self._starting = False
            if self._closed():
                return 1
        self.root.mainloop()
        return 1 if self.had_errors else 0

    def _closed(self) -> bool:
        try:
            return not self.root.winfo_exists()
        except tk.TclError:
            return True


def run_window(analyze, directory: Path | None, scope: str | None = None, config_file=None,
               config_loader=None, practice: Path | None = None) -> int:
    """Shows the window and returns the program's exit code."""
    return ReviewWindow(analyze, directory, scope, config_file=config_file, config_loader=config_loader,
                        practice=practice).run()
