"""
tui_utils.py — Общие утилиты для TUI и управления терминалом.
"""

import curses
import sys
from datetime import datetime

ASCII_LOGO = [
    r"  ____        _                          ____  __  __ ",
    r" | __ )  ___ | |_ _   _  __ _ _ __ __ _ |  _ \|  \/  |",
    r" |  _ \ / _ \| __| | | |/ _` | '__/ _` || | | | |\/| |",
    r" | |_) | (_) | |_| |_| | (_| | | | (_| || |_| | |  | |",
    r" |____/ \___/ \__|\__, |\__,_|_|  \__,_||____/|_|  |_|",
    r"                  |___/    [ botyaradm // TTY Launcher ]",
]


def clear_terminal() -> None:
    """
    Полностью очищает экран терминала и скроллбэк (где поддерживается).
    Безопасно ничего не делает, если stdout не подключён к TTY.
    """
    try:
        if sys.stdout.isatty():
            sys.stdout.write("\033[H\033[2J\033[3J")
            sys.stdout.flush()
    except OSError:
        pass


def safe_addstr(
    win: "curses.window",
    y: int,
    x: int,
    text: str,
    attr: int = 0,
) -> None:
    """
    Безопасно выводит строку в окно curses, не падая на границах экрана.
    """
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x >= max_x or not text:
        return

    if x < 0:
        text = text[-x:]
        x = 0

    avail = max_x - x
    if y == max_y - 1:
        avail -= 1

    if avail <= 0:
        return

    try:
        win.addstr(y, x, text[:avail], attr)
    except curses.error:
        pass


def truncate(text: str, width: int) -> str:
    """Обрезает строку до width символов с ASCII-многоточием."""
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:width]
    return text[: width - 3] + "..."


def decode_escape_sequence(
    stdscr: "curses.window",
    timeout_ms: int,
) -> int:
    """
    Различает реальное нажатие Esc (возвращает 27) и escape-последовательности
    терминала (CSI ^[[A / ^[[B, SS3 ^[OA / ^[OB и др.).
    """
    stdscr.nodelay(True)
    try:
        ch1 = stdscr.getch()
        if ch1 == curses.ERR:
            return 27

        if ch1 in (ord("["), ord("O")):
            ch2 = stdscr.getch()
            if ch2 == ord("A"):
                return curses.KEY_UP
            if ch2 == ord("B"):
                return curses.KEY_DOWN
            if ch2 == ord("H"):
                return curses.KEY_HOME
            if ch2 == ord("F"):
                return curses.KEY_END
            if ch2 in (ord("5"), ord("6")):
                ch3 = stdscr.getch()
                if ch3 == ord("~"):
                    return curses.KEY_PPAGE if ch2 == ord("5") else curses.KEY_NPAGE
            while stdscr.getch() != curses.ERR:
                pass
            return curses.ERR

        while stdscr.getch() != curses.ERR:
            pass
        return curses.ERR
    finally:
        stdscr.nodelay(False)
        stdscr.timeout(timeout_ms)


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    """
    Возвращает правильную форму русского существительного после числа n:
    1 сессия, 2 сессии, 5 сессий (с учётом 11-14).
    """
    mod10 = n % 10
    mod100 = n % 100
    if mod10 == 1 and mod100 != 11:
        return one
    if 2 <= mod10 <= 4 and not 12 <= mod100 <= 14:
        return few
    return many


def format_pointer(pointer_style: str, selected: bool) -> str:
    """
    Возвращает отформатированный указатель для строки списка фиксированной ширины.
    Для невыбранной строки возвращает пробелы ровно той же ширины.
    """
    symbol = (pointer_style or ">>").strip() or ">>"
    width = max(2, len(symbol))
    if selected:
        return f" {symbol.rjust(width)} "
    return " " * (width + 2)


def format_heading_pointer(pointer_style: str) -> str:
    """Возвращает указатель для заголовков экранов."""
    symbol = (pointer_style or ">>").strip() or ">>"
    # Для классического ">>" в заголовках традиционно используется одиночный ">"
    if symbol == ">>":
        return " > "
    return f" {symbol} "


def format_clock(
    time_format: str = "24h",
    show_seconds: bool = True,
    now: datetime | None = None,
) -> str:
    """
    Форматирует время в 24-часовом или 12-часовом формате.

    AM/PM формируется вручную, а не через strftime("%p"): в русской локали
    (ru_RU.UTF-8) glibc возвращает для %p пустую строку, из-за чего 12ч режим
    выглядел неотличимым от 24ч. Ручной суффикс работает в любой локали.
    """
    now = now if now is not None else datetime.now()
    if time_format == "12h":
        hour12 = now.hour % 12 or 12
        suffix = "AM" if now.hour < 12 else "PM"
        base = f"{hour12:02d}:{now.minute:02d}"
        if show_seconds:
            base += f":{now.second:02d}"
        return f"{base} {suffix}"
    base = f"{now.hour:02d}:{now.minute:02d}"
    if show_seconds:
        base += f":{now.second:02d}"
    return base


def format_hour_label(hour: int, time_format: str = "24h") -> str:
    """
    Подпись целого часа для расписания тем.
    24ч: «00:00» … «23:00»; 12ч: «12:00 AM», «01:00 AM» … «11:00 PM».
    """
    hour = int(hour) % 24
    if time_format == "12h":
        hour12 = hour % 12 or 12
        suffix = "AM" if hour < 12 else "PM"
        return f"{hour12:02d}:00 {suffix}"
    return f"{hour:02d}:00"

