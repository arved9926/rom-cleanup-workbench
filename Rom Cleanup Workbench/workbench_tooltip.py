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

"""Tooltips for the entries of an open menu, those that cannot be chosen included: they need one most, to say why.
Tk names only an entry that can be chosen, so under Windows the menu itself is asked which one is highlighted."""

from __future__ import annotations

import sys
import tkinter as tk

_EVERY = 100  # milliseconds between two looks at the menu
_AFTER = 5  # so many looks on the same entry before the tooltip comes


class MenuTooltip:
    """Shows texts (index of the entry -> text) beside menu while it is open: start() before posting, stop() after."""

    def __init__(self, menu: tk.Menu, texts: dict[int, str], colors: tuple[str, str], font):
        self.menu, self.texts = menu, texts
        self.shown: int | None = None
        self._at: int | None = None
        self._looks = 0
        self._seen = False  # the menu was open at least once
        self._timer: str | None = None
        self.window = tk.Toplevel(menu.master)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)  # menus are topmost as well
        background, foreground = colors
        self.label = tk.Label(self.window, background=background, foreground=foreground, font=font, justify="left",
                              wraplength=360, padx=8, pady=6, borderwidth=1, relief="solid")
        self.label.pack()

    def start(self) -> None:
        self._timer = self.window.after(_EVERY, self._look)

    def stop(self) -> None:
        try:
            if self._timer is not None:
                self.window.after_cancel(self._timer)
            self.window.destroy()
        except tk.TclError:  # the program was closed meanwhile
            pass
        self._timer = None

    def _look(self) -> None:
        self._timer = None
        try:
            there, index, place = _windows_entry(self.menu) if sys.platform == "win32" else _tk_entry(self.menu)
            if self._seen and not there:
                self.stop()
                return
            self._seen = self._seen or there
            self.at(index, place)
            self._timer = self.window.after(_EVERY, self._look)
        except tk.TclError:  # the menu is gone
            self.stop()

    def at(self, index: int | None, place) -> None:
        """The highlighted entry and where it is on the screen (left, top, right)."""
        self._looks = self._looks + 1 if index == self._at else 1
        self._at = index
        if index != self.shown and self.shown is not None:
            self.window.withdraw()
            self.shown = None
        if index in self.texts and index != self.shown and self._looks >= _AFTER:
            self.label.configure(text=self.texts[index])
            self.window.update_idletasks()
            left, top, right = place
            x, width = right + 4, self.window.winfo_reqwidth()
            if right <= self.window.winfo_screenwidth() < x + width:  # no room on the right
                x = left - width - 4
            self.window.geometry(f"+{x}+{top}")
            self.window.deiconify()
            self.shown = index


def _tk_entry(menu: tk.Menu):
    """(open, highlighted entry, place) where Tk draws the menu itself (Linux)."""
    if not menu.winfo_viewable():
        return False, None, None
    left, top = menu.winfo_rootx(), menu.winfo_rooty()
    index = menu.index("active")
    if index is None:  # on an entry that cannot be chosen: by the pointer
        x, y = menu.winfo_pointerx() - left, menu.winfo_pointery() - top
        if 0 <= x < menu.winfo_width() and 0 <= y < menu.winfo_height():
            index = menu.index(f"@{y}")
    if index is None:
        return True, None, None
    return True, index, (left, top + menu.yposition(index), left + menu.winfo_width())


def _windows_entry(menu: tk.Menu):
    """(open, highlighted entry, place) of the menu Windows draws. The entries count as in Tk, lines included."""
    import ctypes
    import os
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.SendMessageW.restype = ctypes.c_void_p
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.GetMenuState.argtypes = [ctypes.c_void_p, wintypes.UINT, wintypes.UINT]
    user32.GetMenuItemRect.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(wintypes.RECT)]
    window = user32.FindWindowW("#32768", None)  # the class of every menu
    process = wintypes.DWORD()
    if window:
        user32.GetWindowThreadProcessId(window, ctypes.byref(process))
    if not window or process.value != os.getpid():
        return False, None, None
    handle = user32.SendMessageW(window, 0x01E1, 0, 0)  # MN_GETHMENU
    last = menu.index("end")
    for index in range(last + 1 if handle and last is not None else 0):
        state = user32.GetMenuState(handle, index, 0x0400)  # MF_BYPOSITION
        if state != 0xFFFFFFFF and state != -1 and state & 0x0080:  # MF_HILITE
            place = wintypes.RECT()
            user32.GetMenuItemRect(None, handle, index, ctypes.byref(place))
            return True, index, (place.left, place.top, place.right)
    return True, None, None
