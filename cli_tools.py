"""Small terminal-only CLI helpers for botyaradm."""
from __future__ import annotations

import curses
import os
import shutil
import subprocess
from pathlib import Path
from typing import Sequence


def _choose(stdscr: curses.window, choices: Sequence[str]) -> int | None:
    curses.curs_set(0)
    stdscr.keypad(True)
    selected = 0
    while True:
        stdscr.erase()
        height, width = stdscr.getmaxyx()
        title = "Choose a terminal editor (Enter: launch, Esc: cancel)"
        stdscr.addnstr(0, 0, title, max(0, width - 1), curses.A_BOLD)
        for index, name in enumerate(choices):
            y = index + 2
            if y >= height:
                break
            stdscr.addnstr(y, 2, ("> " if index == selected else "  ") + name,
                           max(0, width - 3), curses.A_REVERSE if index == selected else 0)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (curses.KEY_UP, ord("k")):
            selected = (selected - 1) % len(choices)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected = (selected + 1) % len(choices)
        elif key in (curses.KEY_ENTER, 10, 13):
            return selected
        elif key in (27, ord("q"), ord("Q")):
            return None


def edit_settings_file(path: Path) -> int:
    """Pick an installed terminal editor and launch it on the settings JSON."""
    editors = ("nano", "vim", "nvim", "vi", "micro", "emacs", "helix", "kak")
    available = [editor for editor in editors if shutil.which(editor)]
    if not available:
        print("botyaradm: no supported terminal editor found (nano, vim, vi, micro, emacs, helix, kak).")
        return 127
    if not os.isatty(0) or not os.isatty(1):
        print("botyaradm: --config requires an interactive TTY.")
        return 2
    try:
        chosen = available[curses.wrapper(_choose, available)]
    except curses.error as exc:
        print(f"botyaradm: could not open editor selector: {exc}")
        return 2
    if not chosen:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    return subprocess.call([shutil.which(chosen) or chosen, str(path)])
