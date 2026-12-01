"""
tui_utils.py — Общие утилиты для TUI и управления терминалом.
"""

import curses
import sys
from dataclasses import dataclass
from datetime import datetime

from ascii_art import ASCII_PRESETS
from detector import get_session_type
from i18n import get_language

ASCII_LOGO = list(ASCII_PRESETS["classic"])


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


#: SS3-последовательности функциональных клавиш (xterm: ^[OP … ^[OS).
_SS3_FKEYS = {
    "P": curses.KEY_F1,
    "Q": curses.KEY_F2,
    "R": curses.KEY_F3,
    "S": curses.KEY_F4,
}

#: CSI-последовательности вида ^[[<n>~ (VT100/linux console/xterm).
_CSI_TILDE_KEYS = {
    "1": curses.KEY_HOME,
    "2": curses.KEY_IC,
    "3": curses.KEY_DC,
    "4": curses.KEY_END,
    "5": curses.KEY_PPAGE,
    "6": curses.KEY_NPAGE,
    "7": curses.KEY_HOME,
    "8": curses.KEY_END,
    "11": curses.KEY_F1,
    "12": curses.KEY_F2,
    "13": curses.KEY_F3,
    "14": curses.KEY_F4,
    "15": curses.KEY_F5,
    "17": curses.KEY_F6,
    "18": curses.KEY_F7,
    "19": curses.KEY_F8,
    "20": curses.KEY_F9,
    "21": curses.KEY_F10,
    "23": curses.KEY_F11,
    "24": curses.KEY_F12,
}


def _drain_input(stdscr: "curses.window") -> None:
    """Выбрасывает остаток нераспознанной escape-последовательности."""
    while stdscr.getch() != curses.ERR:
        pass


def decode_escape_sequence(
    stdscr: "curses.window",
    timeout_ms: int,
) -> int:
    """
    Различает реальное нажатие Esc (возвращает 27) и escape-последовательности
    терминала.

    Поддерживаются стрелки (CSI ^[[A и SS3 ^[OA), Home/End, Ins/Del, PgUp/PgDn
    и функциональные клавиши F1–F12 — и в «правильном» виде ^[[12~, и в
    SS3-виде ^[OQ (так xterm присылает F1–F4 в режиме application cursor keys).

    Без этого F2 на экране входа не срабатывала: последовательность ^[OQ
    съедалась как «неизвестная», а её хвост «Q» попадал в поле пароля.
    """
    stdscr.nodelay(True)
    try:
        ch1 = stdscr.getch()
        if ch1 == curses.ERR:
            return 27

        if ch1 == ord("O"):
            ch2 = stdscr.getch()
            if ch2 == curses.ERR:
                return curses.ERR
            if ch2 == ord("A"):
                return curses.KEY_UP
            if ch2 == ord("B"):
                return curses.KEY_DOWN
            if ch2 == ord("C"):
                return curses.KEY_RIGHT
            if ch2 == ord("D"):
                return curses.KEY_LEFT
            if ch2 == ord("H"):
                return curses.KEY_HOME
            if ch2 == ord("F"):
                return curses.KEY_END
            mapped = _SS3_FKEYS.get(chr(ch2)) if 0 <= ch2 < 128 else None
            if mapped is not None:
                return mapped
            _drain_input(stdscr)
            return curses.ERR

        if ch1 == ord("["):
            ch2 = stdscr.getch()
            if ch2 == curses.ERR:
                return curses.ERR
            if ch2 in (ord("A"), ord("B"), ord("C"), ord("D"), ord("H"), ord("F")):
                return {
                    ord("A"): curses.KEY_UP,
                    ord("B"): curses.KEY_DOWN,
                    ord("C"): curses.KEY_RIGHT,
                    ord("D"): curses.KEY_LEFT,
                    ord("H"): curses.KEY_HOME,
                    ord("F"): curses.KEY_END,
                }[ch2]
            # Параметр из цифр (возможно, с модификатором: ^[[1;5A) до «~».
            if ord("0") <= ch2 <= ord("9"):
                digits = chr(ch2)
                ch3 = stdscr.getch()
                while ch3 != curses.ERR and (ord("0") <= ch3 <= ord("9") or ch3 in (ord(";"), ord("?"))):
                    digits += chr(ch3)
                    ch3 = stdscr.getch()
                if ch3 == ord("~"):
                    # «1;5» и подобные модификаторы игнорируем: берём первый номер.
                    base = digits.split(";")[0]
                    mapped = _CSI_TILDE_KEYS.get(base)
                    if mapped is not None:
                        return mapped
            _drain_input(stdscr)
            return curses.ERR

        _drain_input(stdscr)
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


# ─── Стили рамок меню ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class BorderStyle:
    """Набор символов для отрисовки рамок меню."""

    id: str
    name_ru: str
    name_en: str
    desc_ru: str
    desc_en: str
    tl: str
    tr: str
    bl: str
    br: str
    h_top: str
    h_bot: str
    v_left: str
    v_right: str
    hdr_tl: str
    hdr_tr: str
    hdr_bl: str
    hdr_br: str
    hdr_h_top: str
    hdr_h_bot: str
    hdr_v_left: str
    hdr_v_right: str
    sep: str


_BORDER_STYLES_LIST: tuple[BorderStyle, ...] = (
    BorderStyle(
        id="classic",
        name_ru="Классический ASCII",
        name_en="Classic ASCII",
        desc_ru="+===+ шапка и +---+ списки",
        desc_en="+===+ header and +---+ boxes",
        tl="+", tr="+", bl="+", br="+",
        h_top="-", h_bot="-", v_left="|", v_right="|",
        hdr_tl="+", hdr_tr="+", hdr_bl="+", hdr_br="+",
        hdr_h_top="=", hdr_h_bot="=", hdr_v_left="|", hdr_v_right="|",
        sep="-",
    ),
    BorderStyle(
        id="rounded",
        name_ru="Скруглённый (Rounded)",
        name_en="Rounded Unicode",
        desc_ru="╭───╮ мягкие скруглённые углы",
        desc_en="╭───╮ smooth rounded corners",
        tl="╭", tr="╮", bl="╰", br="╯",
        h_top="─", h_bot="─", v_left="│", v_right="│",
        hdr_tl="╭", hdr_tr="╮", hdr_bl="╰", hdr_br="╯",
        hdr_h_top="─", hdr_h_bot="─", hdr_v_left="│", hdr_v_right="│",
        sep="─",
    ),
    BorderStyle(
        id="single",
        name_ru="Тонкий (Single)",
        name_en="Single Line",
        desc_ru="┌───┐ чёткие тонкие линии",
        desc_en="┌───┐ crisp thin box lines",
        tl="┌", tr="┐", bl="└", br="┘",
        h_top="─", h_bot="─", v_left="│", v_right="│",
        hdr_tl="┌", hdr_tr="┐", hdr_bl="└", hdr_br="┘",
        hdr_h_top="─", hdr_h_bot="─", hdr_v_left="│", hdr_v_right="│",
        sep="─",
    ),
    BorderStyle(
        id="double",
        name_ru="Двойной (Double)",
        name_en="Double Line",
        desc_ru="╔═══╗ двойные контурные линии",
        desc_en="╔═══╗ classic double-line frame",
        tl="╔", tr="╗", bl="╚", br="╝",
        h_top="═", h_bot="═", v_left="║", v_right="║",
        hdr_tl="╔", hdr_tr="╗", hdr_bl="╚", hdr_br="╝",
        hdr_h_top="═", hdr_h_bot="═", hdr_v_left="║", hdr_v_right="║",
        sep="═",
    ),
    BorderStyle(
        id="heavy",
        name_ru="Жирный (Heavy)",
        name_en="Heavy Bold",
        desc_ru="┏━━━┓ плотная толстая рамка",
        desc_en="┏━━━┓ thick heavy frame",
        tl="┏", tr="┓", bl="┗", br="┛",
        h_top="━", h_bot="━", v_left="┃", v_right="┃",
        hdr_tl="┏", hdr_tr="┓", hdr_bl="┗", hdr_br="┛",
        hdr_h_top="━", hdr_h_bot="━", hdr_v_left="┃", hdr_v_right="┃",
        sep="━",
    ),
    BorderStyle(
        id="dashed",
        name_ru="Пунктирный (Dashed)",
        name_en="Dashed",
        desc_ru="┌╌╌╌┐ воздушный пунктирный контур",
        desc_en="┌╌╌╌┐ light dashed outline",
        tl="┌", tr="┐", bl="└", br="┘",
        h_top="╌", h_bot="╌", v_left="┆", v_right="┆",
        hdr_tl="┌", hdr_tr="┐", hdr_bl="└", hdr_br="┘",
        hdr_h_top="╌", hdr_h_bot="╌", hdr_v_left="┆", hdr_v_right="┆",
        sep="╌",
    ),
    BorderStyle(
        id="blocks",
        name_ru="Пиксельный (Blocks)",
        name_en="Pixel Blocks",
        desc_ru="▛▀▀▀▜ плотная блочная рамка",
        desc_en="▛▀▀▀▜ solid block-art border",
        tl="▛", tr="▜", bl="▙", br="▟",
        h_top="▀", h_bot="▄", v_left="▌", v_right="▐",
        hdr_tl="▛", hdr_tr="▜", hdr_bl="▙", hdr_br="▟",
        hdr_h_top="▀", hdr_h_bot="▄", hdr_v_left="▌", hdr_v_right="▐",
        sep="▀",
    ),
    BorderStyle(
        id="ascii_double",
        name_ru="Решётки ASCII (#===#)",
        name_en="ASCII Hash (#===#)",
        desc_ru="#===# ретро-рамка с углами #",
        desc_en="#===# retro frame with # corners",
        tl="#", tr="#", bl="#", br="#",
        h_top="=", h_bot="=", v_left="|", v_right="|",
        hdr_tl="#", hdr_tr="#", hdr_bl="#", hdr_br="#",
        hdr_h_top="=", hdr_h_bot="=", hdr_v_left="|", hdr_v_right="|",
        sep="=",
    ),
    BorderStyle(
        id="minimal_line",
        name_ru="Только линии (Minimal)",
        name_en="Lines Only (Minimal)",
        desc_ru="─── горизонтальные разделители без боков",
        desc_en="─── horizontal lines without side walls",
        tl="─", tr="─", bl="─", br="─",
        h_top="─", h_bot="─", v_left=" ", v_right=" ",
        hdr_tl="─", hdr_tr="─", hdr_bl="─", hdr_br="─",
        hdr_h_top="─", hdr_h_bot="─", hdr_v_left=" ", hdr_v_right=" ",
        sep="─",
    ),
)

BORDER_STYLES: dict[str, BorderStyle] = {s.id: s for s in _BORDER_STYLES_LIST}
BORDER_STYLE_IDS: tuple[str, ...] = tuple(s.id for s in _BORDER_STYLES_LIST)


def get_border_style(style_id: str | None) -> BorderStyle:
    """Возвращает BorderStyle по ID (или classic по умолчанию)."""
    if style_id and style_id in BORDER_STYLES:
        return BORDER_STYLES[style_id]
    return BORDER_STYLES["classic"]


def get_border_styles(lang: str | None = None) -> list[tuple[str, str, str]]:
    """Возвращает список [(id, название, описание)] на текущем языке."""
    active = lang if lang in ("ru", "en") else get_language()
    if active == "en":
        return [(s.id, s.name_en, s.desc_en) for s in _BORDER_STYLES_LIST]
    return [(s.id, s.name_ru, s.desc_ru) for s in _BORDER_STYLES_LIST]


def get_border_style_name(style_id: str | None, lang: str | None = None) -> str:
    """Возвращает локализованное название стиля рамок."""
    s = get_border_style(style_id)
    active = lang if lang in ("ru", "en") else get_language()
    return s.name_en if active == "en" else s.name_ru


def format_box_top(
    box_w: int,
    style: BorderStyle,
    title: str = "",
    right_badge: str = "",
    is_header: bool = False,
) -> str:
    """Формирует верхнюю границу блока шириной box_w."""
    tl = style.hdr_tl if is_header else style.tl
    tr_ch = style.hdr_tr if is_header else style.tr
    h_ch = style.hdr_h_top if is_header else style.h_top
    inner_w = max(0, box_w - 2)
    if not title:
        if right_badge:
            fill = max(0, inner_w - len(right_badge))
            return (tl + (h_ch * fill) + right_badge + tr_ch)[:box_w]
        return (tl + (h_ch * inner_w) + tr_ch)[:box_w]
    prefix = f"{tl}{h_ch}[ {title} ]"
    fill = max(0, box_w - len(prefix) - len(right_badge) - 1)
    return (prefix + (h_ch * fill) + right_badge + tr_ch)[:box_w]


def format_box_bottom(
    box_w: int,
    style: BorderStyle,
    right_badge: str = "",
    is_header: bool = False,
) -> str:
    """Формирует нижнюю границу блока шириной box_w."""
    bl = style.hdr_bl if is_header else style.bl
    br = style.hdr_br if is_header else style.br
    h_ch = style.hdr_h_bot if is_header else style.h_bot
    inner_w = max(0, box_w - 2)
    fill = max(0, inner_w - len(right_badge))
    return (bl + (h_ch * fill) + right_badge + br)[:box_w]


def format_sep_line(box_w: int, style: BorderStyle) -> str:
    """Формирует разделительную линию шириной box_w."""
    return (style.sep * max(0, box_w))[:box_w]




def session_type_badge(exec_cmd: str) -> tuple[str, str]:
    """
    Бейдж типа сессии и ключ стиля для него: "[X11]" / "[Wayland]" / "[TTY]".

    Используется и в главном меню, и в настройках («Скрыть DE/WM»), чтобы
    одинаковые сессии выглядели одинаково во всех экранах.
    """
    try:
        session_type = get_session_type(exec_cmd)
    except Exception:
        return "[X11]", "tag_x11"
    if session_type == "wayland":
        return "[Wayland]", "tag_wayland"
    if session_type == "tty":
        return "[TTY]", "tag_tty"
    return "[X11]", "tag_x11"
