"""
menu.py — Интерактивные curses ASCII TUI-экраны botyaradm.

Включает:
  - show_menu(...)            — выбор DE/WM с обратным отсчётом
  - show_user_menu(...)       — выбор системного пользователя (если включено)
  - show_password_prompt(...) — запрос и проверка системного пароля
"""

import curses
import locale
import math
import textwrap
import time
from collections.abc import Callable
from typing import Any

from ascii_art import get_ascii_logo
from config import (
    ASCII_CUSTOM_TEXT,
    ASCII_LOGO_STYLE,
    AUTO_SELECT_TIMEOUT,
    BORDER_STYLE,
    DEFAULT_THEME,
    LAST_MARKER,
    POINTER_STYLE,
    POWER_OPTION_EXEC,
    SETTINGS_OPTION_EXEC,
    SHOW_ASCII_LOGO,
    SHOW_BORDERS,
    SHOW_GREETING,
    SHOW_HINTS,
    SHOW_LAST_MARKER,
    SHOW_SECONDS,
    SHOW_SESSION_TYPE,
    SHOW_STATUS_BAR,
    TIME_FORMAT,
    TTY_OPTION_EXEC,
    USERNAME,
)
from greetings import get_greeting
from history import get_last_user, sort_users
from i18n import (
    get_last_marker,
    get_tty_option_name,
    plural,
    set_language,
    tr,
)
from themes import effective_theme_id, init_theme_colors, reset_tty_palette
from tui_utils import (
    ASCII_LOGO,
    BorderStyle,
    decode_escape_sequence,
    format_box_bottom,
    format_box_top,
    format_clock,
    format_heading_pointer,
    format_pointer,
    format_sep_line,
    get_border_style,
    safe_addstr,
    session_type_badge,
    truncate,
)


def _shortcut_for_index(idx: int) -> str:
    """Возвращает клавишу быстрого выбора для индекса пункта."""
    if idx < 9:
        return str(idx + 1)
    if idx == 9:
        return "0"
    return " "


def _index_for_key(key: int, total: int) -> int | None:
    """Преобразует нажатую цифру (1-9, 0) в индекс пункта."""
    if ord("1") <= key <= ord("9"):
        idx = key - ord("1")
        return idx if idx < total else None
    if key == ord("0"):
        return 9 if total > 9 else None
    return None


def _find_default_index(
    sessions: list[tuple[str, str]],
    last_used_exec: str | None,
) -> tuple[int, tuple[str, str] | None]:
    """Находит индекс и элемент последней запущенной DE/WM."""
    if last_used_exec is None:
        return 0, None

    for idx, (name, exec_cmd) in enumerate(sessions):
        if exec_cmd == last_used_exec:
            return idx, (name, exec_cmd)

    return 0, None


def _session_badge(exec_cmd: str) -> tuple[str, str]:
    """Возвращает текстовый бейдж типа сессии и ключ стиля."""
    return session_type_badge(exec_cmd)


def _draw_logo_or_bar(
    stdscr: "curses.window",
    attrs: dict[str, int],
    y: int,
    left: int,
    box_w: int,
    show_logo: bool,
    show_borders: bool = True,
    logo_lines: list[str] | None = None,
    bstyle: BorderStyle | None = None,
) -> int:
    """Рисует ASCII-логотип или компактный заголовок. Возвращает новый y."""
    bs = bstyle or get_border_style(BORDER_STYLE)
    inner_w = box_w - 2
    active_logo = logo_lines if logo_lines is not None else ASCII_LOGO
    if show_logo and active_logo:
        if show_borders:
            border_top = format_box_top(box_w, bs, is_header=True)
            border_bot = format_box_bottom(box_w, bs, is_header=True)
            safe_addstr(stdscr, y, left, border_top, attrs["border"])
            y += 1
        max_logo_w = max((len(line) for line in active_logo), default=0)
        pad_left = max(0, inner_w - max_logo_w) // 2
        for logo_line in active_logo:
            row_text = ((" " * pad_left) + logo_line)[:inner_w].ljust(inner_w)
            if show_borders:
                safe_addstr(stdscr, y, left, bs.hdr_v_left, attrs["border"])
            safe_addstr(stdscr, y, left + 1, row_text, attrs["accent"])
            if show_borders:
                safe_addstr(stdscr, y, left + box_w - 1, bs.hdr_v_right, attrs["border"])
            y += 1
        if show_borders:
            safe_addstr(stdscr, y, left, border_bot, attrs["border"])
            return y + 1
        return y

    title = "[ botyaradm // TTY ]"
    if show_borders:
        side = max(1, (box_w - len(title) - 2) // 2)
        h_ch = bs.hdr_h_top
        compact_bar = (
            (h_ch * side)
            + " "
            + title
            + " "
            + (h_ch * max(1, box_w - side - len(title) - 2))
        )
        safe_addstr(stdscr, y, left, compact_bar[:box_w], attrs["accent"])
    else:
        pad = max(0, (box_w - len(title)) // 2)
        safe_addstr(stdscr, y, left + pad, title[:box_w], attrs["accent"])
    return y + 1


def _run_curses(fn: Callable[..., Any], *args: Any) -> Any:
    """Запускает curses-экран с очисткой экрана и сбросом палитры TTY при выходе."""
    def _wrapped(stdscr: "curses.window") -> Any:
        try:
            return fn(stdscr, *args)
        finally:
            try:
                stdscr.erase()
                stdscr.refresh()
            except curses.error:
                pass

    try:
        return curses.wrapper(_wrapped)
    finally:
        reset_tty_palette()


# ─── 1. Меню выбора пользователя ──────────────────────


def _user_menu_main(
    stdscr: "curses.window",
    users: list[str],
    theme_id: str,
    default_user: str | None,
    user_settings: dict[str, Any] | None = None,
) -> str | None:
    """Отображает экран выбора системного пользователя."""
    # Тот, под кем входили последним, — сверху (как у списка DE/WM).
    users = sort_users(list(users))
    last_user = get_last_user()

    cfg = user_settings or {}
    if "language" in cfg:
        set_language(cfg.get("language"))
    show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
    bstyle = get_border_style(str(cfg.get("border_style", BORDER_STYLE)))
    pointer_style = str(cfg.get("pointer_style", POINTER_STYLE))
    cfg_show_logo = bool(cfg.get("show_ascii_logo", SHOW_ASCII_LOGO))
    logo_lines = get_ascii_logo(
        str(cfg.get("ascii_logo_style", ASCII_LOGO_STYLE)),
        str(cfg.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
    )
    show_hints = bool(cfg.get("show_hints", SHOW_HINTS))
    cfg_show_last_marker = bool(cfg.get("show_last_marker", SHOW_LAST_MARKER))

    try:
        curses.curs_set(0)
    except curses.error:
        pass
    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass

    stdscr.keypad(True)
    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(cfg) if cfg else theme_id
    attrs = init_theme_colors(applied_theme, stdscr)

    selected_idx = (
        users.index(default_user) if (default_user and default_user in users) else 0
    )
    scroll_offset = 0

    while True:
        desired_theme = effective_theme_id(cfg) if cfg else theme_id
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()
        if max_y < 10 or max_x < 28:
            safe_addstr(stdscr, 0, 0, tr("term_too_small"), attrs["countdown"])
            stdscr.refresh()
            visible_items = 1
        else:
            box_w = min(74, max_x - 2)
            inner_w = box_w - 2
            left = max(1, (max_x - box_w) // 2)

            show_logo = cfg_show_logo and max_y >= 20 and box_w >= 60
            logo_h = (len(logo_lines) + (2 if show_borders else 0)) if show_logo else 1
            fixed_h = logo_h + 7
            visible_items = min(len(users), max(1, max_y - fixed_h))
            if selected_idx < scroll_offset:
                scroll_offset = selected_idx
            elif selected_idx >= scroll_offset + visible_items:
                scroll_offset = max(0, selected_idx - visible_items + 1)
            max_scroll = max(0, len(users) - visible_items)
            scroll_offset = max(0, min(scroll_offset, max_scroll))

            y = max(0, (max_y - (fixed_h + visible_items)) // 2)
            y = _draw_logo_or_bar(stdscr, attrs, y, left, box_w, show_logo, show_borders, logo_lines, bstyle=bstyle)
            y += 1

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("user_menu_heading"), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 2

            top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_top(box_w, bstyle, title=tr("user_menu_list_title"), right_badge=top_scroll),
                    attrs["border"],
                )
            else:
                hdr = f"  {tr('user_menu_list_title')}"
                gap_t = max(1, box_w - len(hdr) - len(top_scroll))
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    (hdr + (" " * gap_t) + top_scroll)[:box_w],
                    attrs["dim"],
                )
            y += 1

            end_idx = min(len(users), scroll_offset + visible_items)
            for i in range(scroll_offset, end_idx):
                uname = users[i]
                is_sel = i == selected_idx
                shortcut = _shortcut_for_index(i)
                pointer = format_pointer(pointer_style, is_sel)
                key_label = f"[{shortcut}] " if shortcut != " " else "    "
                tag = "[USER]"
                # Маркер «последний вход» — как *посл. у последней DE/WM.
                last_marker = (
                    get_last_marker()
                    if (cfg_show_last_marker and last_user is not None and uname == last_user)
                    else ""
                )
                right_meta = " ".join(part for part in (last_marker, tag) if part)
                reserved_right = len(right_meta) + 2
                left_part = f"{pointer}{key_label}{truncate(uname, max(6, inner_w - reserved_right))}"
                gap = max(1, inner_w - len(left_part) - len(right_meta) - 1)

                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                if is_sel:
                    row = (left_part + (" " * gap) + right_meta + " ")[:inner_w]
                    safe_addstr(stdscr, y, left + 1, row.ljust(inner_w), attrs["selected"])
                else:
                    safe_addstr(stdscr, y, left + 1, left_part, attrs["unselected"])
                    safe_addstr(
                        stdscr,
                        y,
                        left + 1 + len(left_part),
                        " " * gap,
                        attrs["unselected"],
                    )
                    meta_x = left + 1 + len(left_part) + gap
                    if last_marker:
                        safe_addstr(stdscr, y, meta_x, last_marker, attrs["last"])
                        meta_x += len(last_marker)
                        if tag:
                            meta_x += 1
                    if tag:
                        safe_addstr(stdscr, y, meta_x, tag, attrs["dim"])
                    safe_addstr(stdscr, y, left + box_w - 2, " ", attrs["unselected"])
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1

            hidden_below = len(users) - end_idx
            bot_scroll = f" v +{hidden_below} " if hidden_below > 0 else ""
            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_bottom(box_w, bstyle, right_badge=bot_scroll),
                    attrs["border"],
                )
            elif bot_scroll:
                safe_addstr(
                    stdscr,
                    y,
                    left + max(0, box_w - len(bot_scroll)),
                    bot_scroll,
                    attrs["dim"],
                )
            y += 2

            if show_hints:
                if show_borders and y < max_y - 1:
                    safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
                    y += 1
                if y < max_y:
                    hints = tr("user_menu_hints")
                    safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

            stdscr.refresh()

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)

        key = stdscr.getch()
        if key == curses.ERR:
            continue
        if key == curses.KEY_RESIZE:
            continue
        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue
        if key == 3:
            raise KeyboardInterrupt
        if key in (ord("q"), ord("Q"), 27):
            return None
        if key in (curses.KEY_ENTER, 10, 13):
            return users[selected_idx]
        digit_idx = _index_for_key(key, len(users))
        if digit_idx is not None:
            return users[digit_idx]

        if key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(users)
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(users)
        elif key in (curses.KEY_HOME, ord("g")):
            selected_idx = 0
        elif key in (curses.KEY_END, ord("G")):
            selected_idx = len(users) - 1
        elif key == curses.KEY_PPAGE:
            selected_idx = max(0, selected_idx - visible_items)
        elif key == curses.KEY_NPAGE:
            selected_idx = min(len(users) - 1, selected_idx + visible_items)

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)


def show_user_menu(
    users: list[str],
    theme_id: str = DEFAULT_THEME,
    default_user: str | None = None,
    user_settings: dict[str, Any] | None = None,
) -> str | None:
    """Показывает меню выбора пользователя и возвращает выбранное имя или None."""
    if not users:
        return None

    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    return _run_curses(_user_menu_main, users, theme_id, default_user, user_settings)


# ─── 2. Запрос пароля ─────────────────────────────────


def _password_change_screen(
    stdscr: "curses.window",
    username: str,
    theme_id: str,
    user_settings: dict[str, Any] | None,
    echo_input: bool,
    tty_hint: str | None,
) -> bool:
    """
    Экран смены просроченного пароля (F2 на экране входа).

    Возвращает True, если пароль удалось сменить: тогда вызывающий код
    начинает вход заново — уже с новым паролем.
    """
    from password_change import change_password

    cfg = user_settings or {}
    if "language" in cfg:
        set_language(cfg.get("language"))
    show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
    bstyle = get_border_style(str(cfg.get("border_style", BORDER_STYLE)))
    pointer_style = str(cfg.get("pointer_style", POINTER_STYLE))
    show_hints = bool(cfg.get("show_hints", SHOW_HINTS))

    try:
        curses.curs_set(1)
    except curses.error:
        pass
    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass
    stdscr.keypad(True)
    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(cfg) if cfg else theme_id
    attrs = init_theme_colors(applied_theme, stdscr)

    fields = [tr("pwd_change_old_label"), tr("pwd_change_new_label"), tr("pwd_change_again_label")]
    values = ["", "", ""]
    active = 0
    error_msg = ""
    checking = False

    while True:
        desired_theme = effective_theme_id(cfg) if cfg else theme_id
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()
        if max_y < 9 or max_x < 34:
            safe_addstr(stdscr, 0, 0, tr("pwd_short"), attrs["greeting"])
            stdscr.refresh()
        else:
            box_w = min(74, max_x - 2)
            inner_w = box_w - 2
            left = max(1, (max_x - box_w) // 2)
            total_h = 12
            y = max(0, (max_y - total_h) // 2)

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("pwd_change_heading", user=username), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 2

            if show_borders:
                safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=tr("pwd_change_box_title")), attrs["border"])
            else:
                safe_addstr(stdscr, y, left, f"  {tr('pwd_change_box_title')}", attrs["dim"])
            y += 1

            cursor_y = y
            cursor_x = left + 1
            for idx, label in enumerate(fields):
                prefix = f"  {label}: "
                masked = values[idx] if echo_input else "*" * len(values[idx])
                line_attr = attrs["accent"] if idx == active else attrs["dim"]
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                safe_addstr(stdscr, y, left + 1, prefix, line_attr)
                safe_addstr(
                    stdscr,
                    y,
                    left + 1 + len(prefix),
                    truncate(masked, max(1, inner_w - len(prefix))).ljust(max(0, inner_w - len(prefix))),
                    attrs["greeting"],
                )
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                if idx == active:
                    cursor_y = y
                    cursor_x = min(left + box_w - 2, left + 1 + len(prefix) + len(masked))
                y += 1

            if show_borders:
                safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle), attrs["border"])
            y += 1

            if checking:
                safe_addstr(stdscr, y, left, truncate(tr("pwd_change_checking"), box_w), attrs["countdown"])
            elif error_msg:
                safe_addstr(stdscr, y, left, truncate(f" [!] {error_msg}", box_w), attrs["error"])
            else:
                safe_addstr(stdscr, y, left, truncate(tr("pwd_change_rules_hint"), box_w), attrs["dim"])
            y += 1

            if show_hints:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(tty_hint or tr("pwd_change_hints"), box_w),
                    attrs["dim"],
                )

            try:
                stdscr.move(cursor_y, cursor_x)
            except curses.error:
                pass
            stdscr.refresh()

        if checking:
            if not values[1]:
                checking = False
                error_msg = tr("pwd_change_empty")
                continue
            if values[1] != values[2]:
                checking = False
                error_msg = tr("pwd_change_mismatch")
                values[1] = values[2] = ""
                active = 1
                continue
            ok, err = change_password(username, values[0], values[1])
            checking = False
            if ok:
                return True
            error_msg = err or tr("pwd_change_failed", err="")
            values[0] = ""
            active = 1
            continue

        key = stdscr.getch()
        if key == curses.ERR:
            continue
        if key == curses.KEY_RESIZE:
            continue
        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue
        if key == 3:
            raise KeyboardInterrupt
        if key == 27:
            return False
        if key in (curses.KEY_UP, curses.KEY_BTAB):
            active = (active - 1) % len(fields)
            error_msg = ""
            continue
        if key in (curses.KEY_DOWN, 9):  # Tab
            active = (active + 1) % len(fields)
            error_msg = ""
            continue
        if key in (curses.KEY_ENTER, 10, 13):
            if active < len(fields) - 1:
                active += 1
                error_msg = ""
            else:
                checking = True
                error_msg = ""
            continue
        if key in (curses.KEY_BACKSPACE, 127, 8):
            if values[active]:
                values[active] = values[active][:-1]
            error_msg = ""
            continue
        if key == 21:  # Ctrl+U
            values[active] = ""
            error_msg = ""
            continue
        if 32 <= key <= 126 or key >= 160:
            try:
                values[active] += chr(key)
            except ValueError:
                continue
            error_msg = ""


def _password_prompt_main(
    stdscr: "curses.window",
    username: str,
    theme_id: str,
    verify_fn: Callable[[str, str], bool],
    user_settings: dict[str, Any] | None = None,
    echo_input: bool = False,
    prompt_label: str | None = None,
    on_auth_failure: Callable[[str, str], str] | None = None,
    offer_password_change: bool = False,
    tty_hint: str | None = None,
    on_escape: Callable[[], None] | None = None,
    notice: str | None = None,
) -> bool:
    """Экран ввода системного пароля с маскировкой звёздочками (или видимым вводом для 2FA)."""
    cfg = user_settings or {}
    if "language" in cfg:
        set_language(cfg.get("language"))
    show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
    bstyle = get_border_style(str(cfg.get("border_style", BORDER_STYLE)))
    pointer_style = str(cfg.get("pointer_style", POINTER_STYLE))
    cfg_show_logo = bool(cfg.get("show_ascii_logo", SHOW_ASCII_LOGO))
    logo_lines = get_ascii_logo(
        str(cfg.get("ascii_logo_style", ASCII_LOGO_STYLE)),
        str(cfg.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
    )
    show_hints = bool(cfg.get("show_hints", SHOW_HINTS))

    try:
        curses.curs_set(1)
    except curses.error:
        pass
    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass

    stdscr.keypad(True)
    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(cfg) if cfg else theme_id
    attrs = init_theme_colors(applied_theme, stdscr)

    password = ""
    error_msg = ""
    checking = False
    hint_text = tty_hint or tr("pwd_hints")
    if offer_password_change:
        hint_text = f"{hint_text}  [F2] {tr('pwd_change_short')}"

    while True:
        desired_theme = effective_theme_id(cfg) if cfg else theme_id
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()

        if max_y < 9 or max_x < 28:
            safe_addstr(stdscr, 0, 0, tr("pwd_short"), attrs["greeting"])
            stdscr.refresh()
        else:
            box_w = min(74, max_x - 2)
            inner_w = box_w - 2
            left = max(1, (max_x - box_w) // 2)

            show_logo = cfg_show_logo and max_y >= 20 and box_w >= 60
            logo_h = (len(logo_lines) + (2 if show_borders else 0)) if show_logo else 1
            total_h = logo_h + 9
            y = max(0, (max_y - total_h) // 2)

            y = _draw_logo_or_bar(stdscr, attrs, y, left, box_w, show_logo, show_borders, logo_lines, bstyle=bstyle)
            y += 1

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("pwd_heading", user=username), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 2

            if notice:
                # Пояснение над полем ввода: в режиме greetd пароль спрашивает
                # сам greetd, и без этого никак не понять, почему форма ввода
                # появилась при выключенной настройке.
                safe_addstr(stdscr, y, left, truncate(notice, box_w), attrs["countdown"])
                y += 1

            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_top(box_w, bstyle, title=tr("pwd_box_title")),
                    attrs["border"],
                )
            else:
                safe_addstr(stdscr, y, left, f"  {tr('pwd_box_title')}", attrs["dim"])
            y += 1

            prompt_prefix = f"  {prompt_label.rstrip()}: " if prompt_label else tr("pwd_prompt")
            max_stars = max(4, inner_w - len(prompt_prefix) - 2)
            if echo_input:
                masked = (
                    ("..." + password[-(max_stars - 3):])
                    if len(password) > max_stars and max_stars > 3
                    else password[:max_stars]
                )
            else:
                masked = "*" * min(len(password), max_stars)
                if len(password) > max_stars:
                    masked = "..." + masked[3:]

            if show_borders:
                safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
            safe_addstr(stdscr, y, left + 1, prompt_prefix, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + 1 + len(prompt_prefix),
                masked.ljust(inner_w - len(prompt_prefix)),
                attrs["greeting"],
            )
            if show_borders:
                safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
            cursor_y = y
            cursor_x = min(left + box_w - 2, left + 1 + len(prompt_prefix) + len(masked))
            y += 1

            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_bottom(box_w, bstyle),
                    attrs["border"],
                )
            y += 1

            if checking:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(tr("pwd_checking"), box_w),
                    attrs["countdown"],
                )
            elif error_msg:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(f" [!] {error_msg}", box_w),
                    attrs["error"],
                )
            y += 2

            if show_hints:
                if show_borders and y < max_y - 1:
                    safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
                    y += 1
                if y < max_y:
                    safe_addstr(
                        stdscr,
                        y,
                        left,
                        truncate(hint_text, box_w),
                        attrs["dim"],
                    )

            try:
                stdscr.move(cursor_y, cursor_x)
            except curses.error:
                pass
            stdscr.refresh()

        if checking:
            ok = verify_fn(username, password)
            checking = False
            if ok:
                return True
            if on_auth_failure is not None:
                try:
                    reason = on_auth_failure(username, password)
                except Exception:
                    reason = ""
                error_msg = reason or tr("pwd_invalid")
            else:
                error_msg = tr("pwd_invalid")
            password = ""
            continue

        key = stdscr.getch()
        if key == curses.ERR:
            continue
        if key == curses.KEY_RESIZE:
            continue
        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue
        if key == 3:
            raise KeyboardInterrupt
        if key == 27:
            # Esc — это выход в настоящий TTY (если он разрешён), а не
            # повторная отрисовка этой же формы. В режиме greetd вызывающий
            # код сам решает, как переключить консоль (on_escape).
            if on_escape is not None:
                try:
                    on_escape()
                except Exception:
                    pass
            return False
        if key == curses.KEY_F2 and offer_password_change:
            if _password_change_screen(
                stdscr,
                username,
                theme_id,
                user_settings,
                echo_input,
                tty_hint,
            ):
                # Пароль сменён — проверяем вход заново, уже новым паролем.
                password = ""
                error_msg = tr("pwd_change_done")
                continue
            error_msg = ""
            continue
        if key in (curses.KEY_ENTER, 10, 13):
            checking = True
            error_msg = ""
            continue
        if key in (curses.KEY_BACKSPACE, 127, 8):
            if password:
                password = password[:-1]
            error_msg = ""
            continue
        # Ctrl+U — очистить поле ввода
        if key == 21:
            password = ""
            error_msg = ""
            continue
        if 32 <= key <= 126 or key >= 160:
            try:
                ch = chr(key)
            except ValueError:
                continue
            password += ch
            error_msg = ""


def show_password_prompt(
    username: str,
    theme_id: str,
    verify_fn: Callable[[str, str], bool],
    user_settings: dict[str, Any] | None = None,
    echo_input: bool = False,
    prompt_label: str | None = None,
    on_auth_failure: Callable[[str, str], str] | None = None,
    offer_password_change: bool = False,
    tty_hint: str | None = None,
    on_escape: Callable[[], None] | None = None,
    notice: str | None = None,
) -> bool:
    """
    Показывает окно ввода пароля. Возвращает True при успешной проверке.

    on_auth_failure(username, answer) -> текст ошибки: вызывающий код может
    объяснить причину отказа («пароль просрочен», «учётка заблокирована»),
    вместо всегда одинакового «неверный пароль».

    offer_password_change=True добавляет прямо на экран входа смену
    просроченного пароля (клавиша F2) — именно она лечит случай, когда
    верный пароль не принимают ни дисплей-менеджер, ни SSH.

    tty_hint подменяет подсказку про Esc (в greetd Esc ведёт в настоящий TTY).

    notice — необязательная строка-пояснение над полем ввода (например, что
    пароль запрашивает сам greetd, а не botyaradm).
    """
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    return _run_curses(
        _password_prompt_main,
        username,
        theme_id,
        verify_fn,
        user_settings,
        echo_input,
        prompt_label,
        on_auth_failure,
        offer_password_change,
        tty_hint,
        on_escape,
        notice,
    )


# ─── 3. Главное меню выбора DE/WM ─────────────────────


def _draw_ui(
    stdscr: "curses.window",
    attrs: dict[str, int],
    greeting: str,
    username: str,
    sessions: list[tuple[str, str]],
    selected_idx: int,
    scroll_offset: int,
    last_used_exec: str | None,
    countdown_active: bool,
    remaining_sec: float,
    countdown_cancelled_msg: bool,
    user_settings: dict[str, Any] | None = None,
    error_msg: str = "",
) -> int:
    """
    Отрисовывает весь TUI-интерфейс главного меню.
    Возвращает количество видимых строк меню.
    """
    cfg = user_settings or {}
    show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
    bstyle = get_border_style(str(cfg.get("border_style", BORDER_STYLE)))
    pointer_style = str(cfg.get("pointer_style", POINTER_STYLE))
    time_format = str(cfg.get("time_format", TIME_FORMAT))
    show_seconds = bool(cfg.get("show_seconds", SHOW_SECONDS))
    cfg_show_logo = bool(cfg.get("show_ascii_logo", SHOW_ASCII_LOGO))
    logo_lines = get_ascii_logo(
        str(cfg.get("ascii_logo_style", ASCII_LOGO_STYLE)),
        str(cfg.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
    )
    cfg_show_status = bool(cfg.get("show_status_bar", SHOW_STATUS_BAR))
    cfg_show_greeting = bool(cfg.get("show_greeting", SHOW_GREETING))
    cfg_show_session_type = bool(cfg.get("show_session_type", SHOW_SESSION_TYPE))
    cfg_show_last_marker = bool(cfg.get("show_last_marker", SHOW_LAST_MARKER))
    cfg_show_hints = bool(cfg.get("show_hints", SHOW_HINTS))
    auto_timeout = int(cfg.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))

    stdscr.erase()
    max_y, max_x = stdscr.getmaxyx()

    if max_y < 8 or max_x < 24:
        safe_addstr(stdscr, 0, 0, tr("term_too_small"), attrs["countdown"])
        stdscr.refresh()
        return 1

    box_w = min(74, max_x - 2)
    inner_w = box_w - 2
    left = max(1, (max_x - box_w) // 2)

    greeting_prefix = format_heading_pointer(pointer_style).lstrip()
    greeting_lines = (
        textwrap.wrap(
            greeting,
            width=max(16, box_w - len(greeting_prefix) - 2),
        )
        or [greeting]
    )[:2] if cfg_show_greeting else []

    show_logo = cfg_show_logo and max_y >= 21 and box_w >= 60
    show_status = cfg_show_status and max_y >= 13

    logo_h = (len(logo_lines) + (2 if show_borders else 0)) if show_logo else 1
    status_h = 1 if show_status else 0
    greeting_h = len(greeting_lines)
    countdown_h = 2 if (countdown_active or countdown_cancelled_msg or error_msg) else 0
    footer_h = (2 if (show_borders and max_y >= 16) else 1) if cfg_show_hints else 0
    menu_borders_h = 2
    spacers_h = 2

    fixed_h = (
        logo_h
        + status_h
        + greeting_h
        + menu_borders_h
        + countdown_h
        + footer_h
        + spacers_h
    )
    avail_for_items = max(1, max_y - fixed_h)
    visible_items = min(len(sessions), avail_for_items)

    if selected_idx < scroll_offset:
        scroll_offset = selected_idx
    elif selected_idx >= scroll_offset + visible_items:
        scroll_offset = max(0, selected_idx - visible_items + 1)
    max_scroll = max(0, len(sessions) - visible_items)
    scroll_offset = max(0, min(scroll_offset, max_scroll))

    total_h = fixed_h + visible_items
    y = max(0, (max_y - total_h) // 2)

    # ─── 1. Шапка / ASCII-логотип ───────────────────────
    y = _draw_logo_or_bar(stdscr, attrs, y, left, box_w, show_logo, show_borders, logo_lines, bstyle=bstyle)

    # ─── 2. Строка статуса ─────────────────────────────
    if show_status:
        now_str = format_clock(time_format, show_seconds)
        # «Продолжить в TTY» — это не DE/WM, поэтому в счётчике не участвует,
        # но по-прежнему выбирается цифрой в общем списке.
        session_count = sum(
            1 for _name, _cmd in sessions if _cmd != TTY_OPTION_EXEC
        )
        sessions_word = plural(
            session_count, "сессия", "сессии", "сессий", "session", "sessions"
        )
        status_text = tr(
            "menu_status_user",
            time=now_str,
            user=username,
            count=session_count,
            sessions_word=sessions_word,
        )
        safe_addstr(stdscr, y, left, truncate(status_text, box_w), attrs["dim"])
        y += 1

    # ─── 3. Приветствие ────────────────────────────────
    for idx, line in enumerate(greeting_lines):
        prefix = greeting_prefix if idx == 0 else (" " * len(greeting_prefix))
        safe_addstr(stdscr, y, left, prefix, attrs["accent"])
        safe_addstr(
            stdscr,
            y,
            left + len(prefix),
            truncate(line, box_w - len(prefix)),
            attrs["greeting"],
        )
        y += 1
    y += 1

    # ─── 4. Блок меню выбора DE/WM ─────────────────────
    top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
    if show_borders:
        safe_addstr(
            stdscr,
            y,
            left,
            format_box_top(box_w, bstyle, title=tr("menu_choose_de"), right_badge=top_scroll),
            attrs["border"],
        )
    else:
        menu_title = f"  {tr('menu_choose_de')}"
        gap_top = max(1, box_w - len(menu_title) - len(top_scroll))
        safe_addstr(
            stdscr,
            y,
            left,
            (menu_title + (" " * gap_top) + top_scroll)[:box_w],
            attrs["dim"],
        )
    y += 1

    end_idx = min(len(sessions), scroll_offset + visible_items)
    for i in range(scroll_offset, end_idx):
        name, exec_cmd = sessions[i]
        is_selected = i == selected_idx
        is_last = cfg_show_last_marker and last_used_exec is not None and exec_cmd == last_used_exec
        is_tty = exec_cmd == TTY_OPTION_EXEC
        shown_name = get_tty_option_name() if is_tty else name

        shortcut = _shortcut_for_index(i)
        pointer = format_pointer(pointer_style, is_selected)
        key_label = f"[{shortcut}] " if shortcut != " " else "    "

        badge_text, badge_style = (
            _session_badge(exec_cmd) if cfg_show_session_type else ("", "dim")
        )
        # Маркер *посл. / *last — слева от типа сессии
        last_marker = get_last_marker() if is_last else ""
        right_meta = " ".join(part for part in (last_marker, badge_text) if part)

        reserved_right = (len(right_meta) + 2) if right_meta else 1
        name_avail = max(6, inner_w - len(pointer) - len(key_label) - reserved_right)
        display_name = truncate(shown_name, name_avail)

        left_part = f"{pointer}{key_label}{display_name}"
        gap = max(1, inner_w - len(left_part) - len(right_meta) - 1)

        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])

        if is_selected:
            full_row = (left_part + (" " * gap) + right_meta + " ")[:inner_w]
            if len(full_row) < inner_w:
                full_row += " " * (inner_w - len(full_row))
            safe_addstr(stdscr, y, left + 1, full_row, attrs["selected"])
        else:
            row_attr = attrs["tty"] if is_tty else attrs["unselected"]
            safe_addstr(stdscr, y, left + 1, left_part, row_attr)
            safe_addstr(
                stdscr,
                y,
                left + 1 + len(left_part),
                " " * gap,
                row_attr,
            )
            meta_x = left + 1 + len(left_part) + gap
            if last_marker:
                safe_addstr(stdscr, y, meta_x, last_marker, attrs["last"])
                meta_x += len(last_marker)
                if badge_text:
                    meta_x += 1  # пробел между *last и бейджем
            if badge_text:
                safe_addstr(stdscr, y, meta_x, badge_text, attrs[badge_style])
            safe_addstr(stdscr, y, left + box_w - 2, " ", row_attr)

        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1

    hidden_below = len(sessions) - end_idx
    bot_scroll = f" v +{hidden_below} " if hidden_below > 0 else ""
    if show_borders:
        safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle, right_badge=bot_scroll), attrs["border"])
    elif bot_scroll:
        safe_addstr(
            stdscr,
            y,
            left + max(0, box_w - len(bot_scroll)),
            bot_scroll,
            attrs["dim"],
        )
    y += 1

    # ─── 5. Блок автозапуска / статуса таймера ─────────
    if countdown_active:
        secs_left = max(1, math.ceil(remaining_sec))
        total_t = max(1, auto_timeout)
        bar_w = 10
        filled = max(0, min(bar_w, round((remaining_sec / total_t) * bar_w)))
        bar = "[" + ("#" * filled) + ("." * (bar_w - filled)) + "]"

        default_name = sessions[selected_idx][0]
        if sessions[selected_idx][1] == TTY_OPTION_EXEC:
            default_name = get_tty_option_name()
        for s_name, s_cmd in sessions:
            if s_cmd == last_used_exec:
                default_name = get_tty_option_name() if s_cmd == TTY_OPTION_EXEC else s_name
                break

        msg = tr(
            "menu_autostart_line",
            name=truncate(default_name, 26),
            secs=secs_left,
            bar=bar,
        )
        safe_addstr(stdscr, y, left, truncate(msg, box_w), attrs["countdown"])
        y += 1
        safe_addstr(
            stdscr,
            y,
            left,
            truncate(tr("menu_autostart_cancel_hint"), box_w),
            attrs["dim"],
        )
        y += 1
    elif error_msg:
        safe_addstr(
            stdscr,
            y,
            left,
            truncate(f" [!] {error_msg}", box_w),
            attrs["error"],
        )
        y += 2
    elif countdown_cancelled_msg:
        safe_addstr(
            stdscr,
            y,
            left,
            truncate(tr("menu_autostart_cancelled"), box_w),
            attrs["dim"],
        )
        y += 2

    y += 1

    # ─── 6. Подвал с подсказками клавиш ────────────────
    if cfg_show_hints:
        if show_borders and footer_h >= 2 and y < max_y - 1:
            safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
            y += 1
        if y < max_y:
            hints = tr("menu_hints_full")
            if box_w < 68:
                hints = tr("menu_hints_short")
            safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

    stdscr.refresh()
    return visible_items


def _curses_main(
    stdscr: "curses.window",
    sessions: list[tuple[str, str]],
    last_used_exec: str | None,
    greeting: str,
    username: str,
    theme_id: str,
    user_settings: dict[str, Any] | None = None,
    allow_autostart: bool = True,
    error_msg: str = "",
) -> tuple[str, str] | None:
    """Основной цикл интерактивного curses-меню."""
    cfg = user_settings or {}
    auto_timeout = int(cfg.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))

    try:
        curses.curs_set(0)
    except curses.error:
        pass

    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass

    stdscr.keypad(True)
    applied_theme = effective_theme_id(cfg) if cfg else theme_id
    attrs = init_theme_colors(applied_theme, stdscr)

    selected_idx, default_result = _find_default_index(sessions, last_used_exec)
    scroll_offset = 0

    active_error = error_msg
    countdown_active = (
        allow_autostart
        and not active_error
        and default_result is not None
        and auto_timeout > 0
    )
    countdown_cancelled_msg = False
    deadline = time.monotonic() + auto_timeout if countdown_active else 0.0

    # Пока идёт обратный отсчёт — перерисовываемся каждые 100 мс, а без него
    # просыпаемся раз в секунду, чтобы на строке статуса шли живые часы.
    timeout_ms = 100 if countdown_active else 1000
    stdscr.timeout(timeout_ms)

    while True:
        # Расписание тем: при смене часа (или включении расписания) тема
        # переприменяется прямо в открытом меню, без перезапуска.
        desired_theme = effective_theme_id(cfg) if cfg else theme_id
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        remaining = max(0.0, deadline - time.monotonic()) if countdown_active else 0.0
        if countdown_active and remaining <= 0.0:
            return default_result

        visible_items = _draw_ui(
            stdscr=stdscr,
            attrs=attrs,
            greeting=greeting,
            username=username,
            sessions=sessions,
            selected_idx=selected_idx,
            scroll_offset=scroll_offset,
            last_used_exec=last_used_exec,
            countdown_active=countdown_active,
            remaining_sec=remaining,
            countdown_cancelled_msg=countdown_cancelled_msg,
            user_settings=cfg,
            error_msg=active_error,
        )

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)

        key = stdscr.getch()

        if key == curses.ERR:
            continue

        if key == curses.KEY_RESIZE:
            continue

        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue

        active_error = ""

        # Любая реальная клавиша отменяет таймер автозапуска
        if countdown_active:
            countdown_active = False
            countdown_cancelled_msg = True
            timeout_ms = 1000
            stdscr.timeout(timeout_ms)

        if key == 3:
            raise KeyboardInterrupt

        if key in (ord("q"), ord("Q")):
            return (get_tty_option_name(), TTY_OPTION_EXEC)

        if key == 27:
            return None

        if key in (ord("w"), ord("W")):
            return (tr("menu_settings_label"), SETTINGS_OPTION_EXEC)

        if key in (ord("p"), ord("P")):
            return (tr("menu_power_label"), POWER_OPTION_EXEC)

        if key in (curses.KEY_ENTER, 10, 13):
            return sessions[selected_idx]

        digit_idx = _index_for_key(key, len(sessions))
        if digit_idx is not None:
            return sessions[digit_idx]

        if key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(sessions)
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(sessions)
        elif key in (curses.KEY_HOME, ord("g")):
            selected_idx = 0
        elif key in (curses.KEY_END, ord("G")):
            selected_idx = len(sessions) - 1
        elif key == curses.KEY_PPAGE:
            selected_idx = max(0, selected_idx - visible_items)
        elif key == curses.KEY_NPAGE:
            selected_idx = min(len(sessions) - 1, selected_idx + visible_items)

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)


def show_menu(
    sessions: list[tuple[str, str]],
    last_used_exec: str | None = None,
    username: str | None = None,
    theme_id: str = DEFAULT_THEME,
    user_settings: dict[str, Any] | None = None,
    allow_autostart: bool = True,
    error_msg: str = "",
) -> tuple[str, str] | None:
    """
    Показывает интерактивное curses-меню и возвращает выбор пользователя.
    """
    if not sessions:
        return None

    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    if user_settings and "language" in user_settings:
        set_language(user_settings.get("language"))

    active_user = username or USERNAME
    greeting = get_greeting(active_user)

    return _run_curses(
        _curses_main,
        sessions,
        last_used_exec,
        greeting,
        active_user,
        theme_id,
        user_settings,
        allow_autostart,
        error_msg,
    )


# ─── 4. Меню управления питанием (клавиша `p`) ────────


def _get_power_options() -> list[tuple[str, str, str]]:
    return [
        ("reboot", tr("power_reboot_title"), tr("power_reboot_desc")),
        ("poweroff", tr("power_poweroff_title"), tr("power_poweroff_desc")),
        ("suspend", tr("power_suspend_title"), tr("power_suspend_desc")),
        ("cancel", tr("power_cancel_title"), tr("power_cancel_desc")),
    ]


def _power_menu_main(
    stdscr: "curses.window",
    theme_id: str,
    user_settings: dict[str, Any] | None = None,
    error_msg: str = "",
) -> str | None:
    """
    Интерактивное меню управления питанием с подтверждением действия.
    Возвращает 'reboot', 'poweroff', 'suspend' или None (отмена).
    """
    cfg = user_settings or {}
    if "language" in cfg:
        set_language(cfg.get("language"))
    power_options = _get_power_options()
    show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
    bstyle = get_border_style(str(cfg.get("border_style", BORDER_STYLE)))
    pointer_style = str(cfg.get("pointer_style", POINTER_STYLE))
    cfg_show_logo = bool(cfg.get("show_ascii_logo", SHOW_ASCII_LOGO))
    logo_lines = get_ascii_logo(
        str(cfg.get("ascii_logo_style", ASCII_LOGO_STYLE)),
        str(cfg.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
    )
    show_hints = bool(cfg.get("show_hints", SHOW_HINTS))

    try:
        curses.curs_set(0)
    except curses.error:
        pass
    if hasattr(curses, "set_escdelay"):
        try:
            curses.set_escdelay(25)
        except curses.error:
            pass

    stdscr.keypad(True)
    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(cfg) if cfg else theme_id
    attrs = init_theme_colors(applied_theme, stdscr)

    selected_idx = 0
    pending_confirm: tuple[str, str] | None = None  # (action_id, title)
    err_text = error_msg

    while True:
        desired_theme = effective_theme_id(cfg) if cfg else theme_id
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()
        if max_y < 10 or max_x < 28:
            safe_addstr(stdscr, 0, 0, tr("term_too_small"), attrs["countdown"])
            stdscr.refresh()
        else:
            box_w = min(74, max_x - 2)
            inner_w = box_w - 2
            left = max(1, (max_x - box_w) // 2)

            show_logo = cfg_show_logo and max_y >= 22 and box_w >= 60
            logo_h = (len(logo_lines) + (2 if show_borders else 0)) if show_logo else 1
            extra_h = 2 if (pending_confirm or err_text) else 0
            footer_h = (2 if show_borders else 1) if show_hints else 0
            total_h = logo_h + 6 + len(power_options) + extra_h + footer_h
            y = max(0, (max_y - total_h) // 2)

            y = _draw_logo_or_bar(stdscr, attrs, y, left, box_w, show_logo, show_borders, logo_lines, bstyle=bstyle)
            y += 1

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("power_heading"), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 2

            if show_borders:
                safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=tr("power_box_title")), attrs["border"])
            else:
                safe_addstr(stdscr, y, left, f"  {tr('power_box_title')}", attrs["dim"])
            y += 1

            for i, (_act, title, desc) in enumerate(power_options):
                is_sel = i == selected_idx
                pointer = format_pointer(pointer_style, is_sel)
                key_label = f"[{i + 1}] "
                right_desc = truncate(desc, max(10, inner_w // 2 - 2))
                avail_title = max(8, inner_w - len(pointer) - len(key_label) - len(right_desc) - 2)
                left_part = f"{pointer}{key_label}{truncate(title, avail_title)}"
                gap = max(1, inner_w - len(left_part) - len(right_desc) - 1)

                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                if is_sel:
                    row = (left_part + (" " * gap) + right_desc + " ")[:inner_w]
                    safe_addstr(stdscr, y, left + 1, row.ljust(inner_w), attrs["selected"])
                else:
                    safe_addstr(stdscr, y, left + 1, left_part, attrs["unselected"])
                    safe_addstr(stdscr, y, left + 1 + len(left_part), " " * gap, attrs["unselected"])
                    safe_addstr(stdscr, y, left + 1 + len(left_part) + gap, right_desc, attrs["dim"])
                    safe_addstr(stdscr, y, left + box_w - 2, " ", attrs["unselected"])
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1

            if show_borders:
                safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle), attrs["border"])
            y += 1

            if pending_confirm:
                _act, title = pending_confirm
                msg = tr("power_confirm", title=title)
                safe_addstr(stdscr, y, left, truncate(msg, box_w), attrs["countdown"])
                y += 2
            elif err_text:
                safe_addstr(stdscr, y, left, truncate(f" [!] {err_text}", box_w), attrs["error"])
                y += 2
            else:
                y += 1

            if show_hints:
                if show_borders and y < max_y - 1:
                    safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
                    y += 1
                if y < max_y:
                    hints = tr("power_hints")
                    safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

            stdscr.refresh()

        key = stdscr.getch()
        if key == curses.ERR:
            continue
        if key == curses.KEY_RESIZE:
            continue
        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue
        if key == 3:
            raise KeyboardInterrupt

        if pending_confirm is not None:
            if key in (curses.KEY_ENTER, 10, 13, ord("y"), ord("Y")):
                return pending_confirm[0]
            if key in (27, ord("n"), ord("N"), ord("q"), ord("Q")):
                pending_confirm = None
            continue

        if key in (ord("q"), ord("Q"), 27):
            return None

        chosen_idx: int | None = None
        if key in (curses.KEY_ENTER, 10, 13):
            chosen_idx = selected_idx
        else:
            digit_idx = _index_for_key(key, len(power_options))
            if digit_idx is not None:
                selected_idx = digit_idx
                chosen_idx = digit_idx

        if chosen_idx is not None:
            act_id, act_title, _desc = power_options[chosen_idx]
            if act_id == "cancel":
                return None
            pending_confirm = (act_id, act_title)
            err_text = ""
            continue

        if key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(power_options)
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(power_options)
        elif key in (curses.KEY_HOME, ord("g")):
            selected_idx = 0
        elif key in (curses.KEY_END, ord("G")):
            selected_idx = len(power_options) - 1


def show_power_menu(
    theme_id: str = DEFAULT_THEME,
    user_settings: dict[str, Any] | None = None,
    error_msg: str = "",
) -> str | None:
    """Показывает меню управления питанием. Возвращает действие или None."""
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    return _run_curses(_power_menu_main, theme_id, user_settings, error_msg)
