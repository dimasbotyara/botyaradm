"""
settings_menu.py — Полноценное меню настроек botyaradm (клавиша `w`).

Особенности:
  - открывается поверх главного меню в любой момент;
  - показывает все настройки одним прокручиваемым списком;
  - применяет и сохраняет изменения сразу при переключении;
  - включает подэкран скрытия DE/WM и ручную проверку обновлений через `git pull`;
  - [Esc/q] возвращает в главное меню.
"""

import curses
import locale
import textwrap
from collections.abc import Callable
from datetime import datetime
from typing import Any

from ascii_art import (
    ASCII_CUSTOM_MAX_LEN,
    ASCII_LOGO_STYLE_IDS,
    get_ascii_logo,
    get_ascii_logo_styles,
    get_ascii_style_name,
    render_custom_text,
)
from config import (
    ASCII_CUSTOM_TEXT,
    ASCII_LOGO_STYLE,
    AUTO_SELECT_TIMEOUT,
    AUTO_SELECT_TIMEOUT_OPTIONS,
    BORDER_STYLE,
    DEFAULT_LANGUAGE,
    DEFAULT_THEME,
    POINTER_STYLE,
    POINTER_STYLES,
    SHOW_BORDERS,
    SHOW_HINTS,
    TIME_FORMAT,
    TTY_OPTION_EXEC,
)
from fuzzy_search import filter_indices
from i18n import (
    LANGUAGE_NAMES,
    LANGUAGE_OPTIONS,
    SUPPORTED_LANGUAGES,
    get_last_marker,
    get_pointer_styles,
    get_tty_option_name,
    plural,
    set_language,
    tr,
)
from settings import default_settings, save_settings
from setup_wizard import _prompt_step
from themes import (
    APP_THEME_SPEC,
    THEME_ORDER,
    THEMES,
    are_random_themes_hidden,
    build_hidden_theme_options,
    build_theme_picker_options,
    effective_theme_id,
    format_hidden_themes_summary,
    get_theme_schedule_presets,
    get_visible_theme_ids,
    init_theme_colors,
    is_rule_covered_by_others,
    reset_tty_palette,
    resolve_hidden_theme_ids,
    resolve_schedule_for_hour,
    resolve_theme_spec,
    theme_display_name,
    theme_spec_name,
)
from tui_utils import (
    BORDER_STYLE_IDS,
    decode_escape_sequence,
    format_box_bottom,
    format_box_top,
    format_heading_pointer,
    format_hour_label,
    format_pointer,
    format_sep_line,
    get_border_style,
    get_border_style_name,
    get_border_styles,
    safe_addstr,
    session_type_badge,
    truncate,
)
from updater import is_git_repo, run_git_update


def _draw_settings_box(
    stdscr: "curses.window",
    attrs: dict[str, int],
    rows: list[dict[str, Any]],
    selected_idx: int,
    scroll_offset: int,
    show_borders: bool = True,
    pointer_style: str = ">>",
    show_hints: bool = True,
    banner_left: str | None = None,
    banner_right: str = "[w] ",
    heading: str | None = None,
    subtitle: str | None = None,
    list_title_base: str | None = None,
    hints: str | None = None,
    searchable: bool = False,
    search_mode: bool = False,
    search_query: str = "",
    border_style: str = BORDER_STYLE,
) -> int:
    """Отрисовывает экран меню настроек. Возвращает число видимых строк."""
    if banner_left is None:
        banner_left = tr("settings_banner")
    if heading is None:
        heading = tr("settings_heading")
    if subtitle is None:
        subtitle = tr("settings_subtitle")
    if list_title_base is None:
        list_title_base = tr("settings_list_title")

    stdscr.erase()
    max_y, max_x = stdscr.getmaxyx()

    if max_y < 10 or max_x < 28:
        safe_addstr(stdscr, 0, 0, tr("term_too_small"), attrs["countdown"])
        stdscr.refresh()
        return 1

    bstyle = get_border_style(border_style)
    box_w = min(74, max_x - 2)
    inner_w = box_w - 2
    left = max(1, (max_x - box_w) // 2)

    header_h = 4 if show_borders else 2
    menu_chrome_h = 2
    footer_h = (2 if show_borders else 1) if show_hints else 0
    spacers_h = 2

    fixed_h = header_h + menu_chrome_h + footer_h + spacers_h
    avail_items = max(1, max_y - fixed_h)
    visible_items = min(len(rows), avail_items) if rows else 1

    if selected_idx < scroll_offset:
        scroll_offset = selected_idx
    elif selected_idx >= scroll_offset + visible_items:
        scroll_offset = max(0, selected_idx - visible_items + 1)
    max_scroll = max(0, len(rows) - visible_items)
    scroll_offset = max(0, min(scroll_offset, max_scroll))

    total_h = fixed_h + visible_items
    y = max(0, (max_y - total_h) // 2)

    # ─── 1. Шапка настроек ─────────────────────────────
    gap_banner = max(1, inner_w - len(banner_left) - len(banner_right))
    banner_mid = (banner_left + (" " * gap_banner) + banner_right)[:inner_w]
    if show_borders:
        top_border = format_box_top(box_w, bstyle, is_header=True)
        bot_border = format_box_bottom(box_w, bstyle, is_header=True)
        safe_addstr(stdscr, y, left, top_border, attrs["border"])
        y += 1
        safe_addstr(stdscr, y, left, bstyle.hdr_v_left, attrs["border"])
        safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
        safe_addstr(stdscr, y, left + box_w - 1, bstyle.hdr_v_right, attrs["border"])
        y += 1
        safe_addstr(stdscr, y, left, bot_border, attrs["border"])
        y += 1
    else:
        safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
        y += 1

    # ─── 2. Заголовок и подзаголовок ───────────────────
    heading_ptr = format_heading_pointer(pointer_style)
    safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
    safe_addstr(
        stdscr,
        y,
        left + len(heading_ptr),
        truncate(heading, box_w - len(heading_ptr)),
        attrs["greeting"],
    )
    y += 1
    safe_addstr(stdscr, y, left, truncate(subtitle, box_w), attrs["dim"])
    y += 1

    if searchable:
        if search_mode:
            search_line = tr("found_count", query=search_query, count=len(rows))
            safe_addstr(stdscr, y, left, truncate(search_line, box_w), attrs["accent"])
        else:
            safe_addstr(
                stdscr,
                y,
                left,
                truncate(tr("settings_search_prompt"), box_w),
                attrs["dim"],
            )
    y += 1

    # ─── 3. Список настроек ────────────────────────────
    top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
    counter = f"{selected_idx + 1}/{len(rows)}" if rows else "0/0"
    if show_borders:
        safe_addstr(
            stdscr,
            y,
            left,
            format_box_top(box_w, bstyle, title=f"{list_title_base} ({counter})", right_badge=top_scroll),
            attrs["border"],
        )
    else:
        list_title = f"  {list_title_base} ({counter})"
        gap_top = max(1, box_w - len(list_title) - len(top_scroll))
        safe_addstr(
            stdscr,
            y,
            left,
            (list_title + (" " * gap_top) + top_scroll)[:box_w],
            attrs["dim"],
        )
    y += 1

    if not rows:
        empty_msg = tr("empty_search")
        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        safe_addstr(
            stdscr,
            y,
            left + 1,
            truncate(empty_msg, inner_w).ljust(inner_w),
            attrs["dim"],
        )
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1
        end_idx = 0
    else:
        end_idx = min(len(rows), scroll_offset + visible_items)
        for i in range(scroll_offset, end_idx):
            row = rows[i]
            label: str = row["label"]
            value: str = row["value"]
            enabled: bool = row["enabled"]
            is_sel = i == selected_idx

            pointer = format_pointer(pointer_style, is_sel)
            shortcut = str(i + 1) if (not search_mode and i < 9) else (
                "0" if (not search_mode and i == 9) else " "
            )
            key_tag = f"[{shortcut}] " if shortcut != " " else "    "

            value_w = max(10, inner_w // 2 - 2)
            if row.get("wide_value"):
                # «Тема оформления» показывает две темы сразу:
                # Gruvbox Dark (Tokyo Night Storm) — отдаём ей больше места.
                value_w = max(value_w, min(len(value), inner_w - 22))
            right_value = truncate(value, value_w)
            avail_label = max(
                8,
                inner_w - len(pointer) - len(key_tag) - (len(right_value) + 2 if right_value else 1),
            )
            left_part = f"{pointer}{key_tag}{truncate(label, avail_label)}"
            gap = max(1, inner_w - len(left_part) - len(right_value) - 1)

            if show_borders:
                safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
            if is_sel:
                row_text = (left_part + (" " * gap) + right_value + " ")[:inner_w]
                if len(row_text) < inner_w:
                    row_text += " " * (inner_w - len(row_text))
                safe_addstr(stdscr, y, left + 1, row_text, attrs["selected"])
            else:
                label_attr = attrs["unselected"] if enabled else attrs["dim"]
                value_attr = attrs["accent"] if enabled else attrs["dim"]
                safe_addstr(stdscr, y, left + 1, left_part, label_attr)
                safe_addstr(
                    stdscr,
                    y,
                    left + 1 + len(left_part),
                    " " * gap,
                    label_attr,
                )
                if right_value:
                    safe_addstr(
                        stdscr,
                        y,
                        left + 1 + len(left_part) + gap,
                        right_value,
                        value_attr,
                    )
                safe_addstr(stdscr, y, left + box_w - 2, " ", label_attr)
            if show_borders:
                safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
            y += 1

    hidden_below = max(0, len(rows) - end_idx)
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
    y += 1

    # ─── 4. Подвал с подсказками ───────────────────────
    if show_hints:
        if show_borders and y < max_y - 1:
            safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
            y += 1
        if y < max_y:
            if search_mode:
                hint_text = tr("settings_hints_search")
                if box_w < 72:
                    hint_text = tr("settings_hints_search_short")
            else:
                hint_text = hints
                if hint_text is None:
                    hint_text = tr("settings_hints_normal")
                    if box_w < 70:
                        hint_text = tr("settings_hints_normal_short")
            safe_addstr(stdscr, y, left, truncate(hint_text, box_w), attrs["dim"])

    stdscr.refresh()
    return visible_items


def _hidden_sessions_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    available_sessions: list[tuple[str, str]],
    hidden_set: set[str],
    show_borders: bool,
    pointer_style: str,
    show_hints: bool,
    theme_resolver: Callable[[], str] | None = None,
    border_style: str = BORDER_STYLE,
) -> list[str]:
    """
    Подэкран выбора скрытых DE/WM и TTY (чекбоксы).
    [Space/Enter] переключает видимость, [Esc/q] возвращается назад.
    Скрыть последний оставшийся видимый пункт нельзя.
    """
    bstyle = get_border_style(border_style)
    items = list(available_sessions)
    selected_idx = 0
    scroll_offset = 0
    warning_msg = ""
    timeout_ms = 1000 if theme_resolver is not None else -1
    applied_theme = theme_resolver() if theme_resolver is not None else None
    stdscr.timeout(timeout_ms)

    while True:
        if theme_resolver is not None:
            desired_theme = theme_resolver()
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

            header_h = 4 if show_borders else 2
            footer_h = (2 if show_borders else 1) if show_hints else 0
            fixed_h = header_h + 2 + footer_h + 2
            avail_items = max(1, max_y - fixed_h)
            visible_items = min(max(1, len(items)), avail_items)

            if items:
                if selected_idx < scroll_offset:
                    scroll_offset = selected_idx
                elif selected_idx >= scroll_offset + visible_items:
                    scroll_offset = max(0, selected_idx - visible_items + 1)
                max_scroll = max(0, len(items) - visible_items)
                scroll_offset = max(0, min(scroll_offset, max_scroll))

            total_h = fixed_h + visible_items
            y = max(0, (max_y - total_h) // 2)

            banner_left = tr("hs_banner")
            banner_right = f"[{tr('hidden_n', n=len(hidden_set))}] "
            gap_b = max(1, inner_w - len(banner_left) - len(banner_right))
            banner_mid = (banner_left + (" " * gap_b) + banner_right)[:inner_w]
            if show_borders:
                top_border = format_box_top(box_w, bstyle, is_header=True)
                bot_border = format_box_bottom(box_w, bstyle, is_header=True)
                safe_addstr(stdscr, y, left, top_border, attrs["border"])
                y += 1
                safe_addstr(stdscr, y, left, bstyle.hdr_v_left, attrs["border"])
                safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
                safe_addstr(stdscr, y, left + box_w - 1, bstyle.hdr_v_right, attrs["border"])
                y += 1
                safe_addstr(stdscr, y, left, bot_border, attrs["border"])
                y += 1
            else:
                safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
                y += 1

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("hs_heading"), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 1
            if warning_msg:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(f"   [!] {warning_msg}", box_w),
                    attrs["error"],
                )
            else:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(tr("hs_subtitle"), box_w),
                    attrs["dim"],
                )
            y += 2

            top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_top(box_w, bstyle, title=tr("hs_list_title"), right_badge=top_scroll),
                    attrs["border"],
                )
            else:
                hdr = f"  {tr('hs_list_title')}"
                gap_t = max(1, box_w - len(hdr) - len(top_scroll))
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    (hdr + (" " * gap_t) + top_scroll)[:box_w],
                    attrs["dim"],
                )
            y += 1

            if not items:
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                safe_addstr(
                    stdscr,
                    y,
                    left + 1,
                    truncate(tr("hs_empty"), inner_w).ljust(inner_w),
                    attrs["dim"],
                )
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1
                end_idx = 0
            else:
                end_idx = min(len(items), scroll_offset + visible_items)
                for i in range(scroll_offset, end_idx):
                    name, cmd = items[i]
                    shown_name = get_tty_option_name() if cmd == TTY_OPTION_EXEC else name
                    is_sel = i == selected_idx
                    is_hidden = cmd in hidden_set
                    pointer = format_pointer(pointer_style, is_sel)
                    box_mark = "[x] " if is_hidden else "[ ] "
                    status_tag = tr("status_hidden") if is_hidden else tr("status_visible")
                    badge_text, badge_style = session_type_badge(cmd)
                    right_meta = f"{badge_text} {status_tag}"
                    avail_name = max(8, inner_w - len(pointer) - len(box_mark) - len(right_meta) - 2)
                    left_part = f"{pointer}{box_mark}{truncate(shown_name, avail_name)}"
                    gap = max(1, inner_w - len(left_part) - len(right_meta) - 1)

                    if show_borders:
                        safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                    if is_sel:
                        row = (left_part + (" " * gap) + right_meta + " ")[:inner_w]
                        safe_addstr(stdscr, y, left + 1, row.ljust(inner_w), attrs["selected"])
                    else:
                        row_attr = attrs["dim"] if is_hidden else attrs["unselected"]
                        tag_attr = attrs["error"] if is_hidden else attrs["accent"]
                        safe_addstr(stdscr, y, left + 1, left_part, row_attr)
                        safe_addstr(stdscr, y, left + 1 + len(left_part), " " * gap, row_attr)
                        meta_x = left + 1 + len(left_part) + gap
                        # Бейдж типа сессии — приглушённым цветом, статус — как раньше.
                        safe_addstr(
                            stdscr, y, meta_x, badge_text, attrs.get(badge_style, attrs["dim"])
                        )
                        safe_addstr(
                            stdscr, y, meta_x + len(badge_text) + 1, status_tag, tag_attr
                        )
                        safe_addstr(stdscr, y, left + box_w - 2, " ", row_attr)
                    if show_borders:
                        safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                    y += 1

            hidden_below = max(0, len(items) - end_idx)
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
            y += 1

            if show_hints:
                if show_borders and y < max_y - 1:
                    safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
                    y += 1
                if y < max_y:
                    hints = tr("hs_hints")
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
        if key in (ord("q"), ord("Q"), 27):
            return sorted(hidden_set)
        if not items:
            continue

        if key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            cmd = items[selected_idx][1]
            if cmd in hidden_set:
                hidden_set.remove(cmd)
                warning_msg = ""
            else:
                visible_now = sum(1 for _n, c in items if c not in hidden_set)
                if visible_now <= 1:
                    warning_msg = tr("hs_warn_last")
                else:
                    hidden_set.add(cmd)
                    warning_msg = ""
        elif key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(items)
            warning_msg = ""
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(items)
            warning_msg = ""
        elif key in (curses.KEY_HOME, ord("g")):
            selected_idx = 0
        elif key in (curses.KEY_END, ord("G")):
            selected_idx = len(items) - 1
        elif key == curses.KEY_PPAGE:
            selected_idx = max(0, selected_idx - visible_items)
        elif key == curses.KEY_NPAGE:
            selected_idx = min(len(items) - 1, selected_idx + visible_items)


def _hidden_themes_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    result: dict[str, Any],
    apply_and_save: Callable[[], None],
    show_borders: bool,
    pointer_style: str,
    show_hints: bool,
    border_style: str = BORDER_STYLE,
) -> None:
    """
    Подэкран «Скрывать темы» с мультивыбором (чекбоксы):
      - групповые фильтры: светлые, тёмные, случайные режимы, семейства;
      - все конкретные темы;
      - поиск [/] через botyaramatch;
      - [c] сбросить все фильтры;
      - защита от скрытия всех 39 тем (минимум 1 тема должна остаться).
    Изменения применяются и сохраняются мгновенно.
    """
    bstyle = get_border_style(border_style)
    options = build_hidden_theme_options()
    search_corpus = [(label, desc) for _rule, label, desc in options]
    ordered_rules = [rule for rule, _label, _desc in options]
    active_rules: set[str] = set(result.get("hidden_themes", []))

    selected_idx = 0
    scroll_offset = 0
    warning_msg = ""
    query = ""
    search_mode = False

    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(result)

    def _sync_rules() -> None:
        # Сохраняем в каноническом порядке списка опций.
        result["hidden_themes"] = [r for r in ordered_rules if r in active_rules]
        apply_and_save()

    while True:
        desired_theme = effective_theme_id(result)
        if desired_theme != applied_theme:
            attrs = init_theme_colors(desired_theme, stdscr)
            applied_theme = desired_theme

        if query:
            view_indices = filter_indices(query, search_corpus)
        else:
            view_indices = list(range(len(options)))
        view_count = len(view_indices)
        selected_idx = max(0, min(selected_idx, view_count - 1)) if view_count else 0

        hidden_ids = resolve_hidden_theme_ids(active_rules)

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

            header_h = 4 if show_borders else 2
            footer_h = (2 if show_borders else 1) if show_hints else 0
            fixed_h = header_h + 2 + footer_h + 2
            avail_items = max(1, max_y - fixed_h)
            visible_items = min(max(1, view_count), avail_items)

            if view_count:
                if selected_idx < scroll_offset:
                    scroll_offset = selected_idx
                elif selected_idx >= scroll_offset + visible_items:
                    scroll_offset = max(0, selected_idx - visible_items + 1)
                max_scroll = max(0, view_count - visible_items)
                scroll_offset = max(0, min(scroll_offset, max_scroll))
            else:
                scroll_offset = 0

            total_h = fixed_h + visible_items
            y = max(0, (max_y - total_h) // 2)

            banner_left = tr("ht_banner")
            banner_right = f"[{tr('hidden_n_of_m', n=len(hidden_ids), m=len(THEME_ORDER))}] "
            gap_b = max(1, inner_w - len(banner_left) - len(banner_right))
            banner_mid = (banner_left + (" " * gap_b) + banner_right)[:inner_w]
            if show_borders:
                top_border = format_box_top(box_w, bstyle, is_header=True)
                bot_border = format_box_bottom(box_w, bstyle, is_header=True)
                safe_addstr(stdscr, y, left, top_border, attrs["border"])
                y += 1
                safe_addstr(stdscr, y, left, bstyle.hdr_v_left, attrs["border"])
                safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
                safe_addstr(stdscr, y, left + box_w - 1, bstyle.hdr_v_right, attrs["border"])
                y += 1
                safe_addstr(stdscr, y, left, bot_border, attrs["border"])
                y += 1
            else:
                safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
                y += 1

            heading_ptr = format_heading_pointer(pointer_style)
            safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
            safe_addstr(
                stdscr,
                y,
                left + len(heading_ptr),
                truncate(tr("ht_heading"), box_w - len(heading_ptr)),
                attrs["greeting"],
            )
            y += 1
            if warning_msg:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(f"   [!] {warning_msg}", box_w),
                    attrs["error"],
                )
            else:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(tr("ht_subtitle"), box_w),
                    attrs["dim"],
                )
            y += 1

            if search_mode:
                search_line = tr("found_count", query=query, count=view_count)
                safe_addstr(stdscr, y, left, truncate(search_line, box_w), attrs["accent"])
            else:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    truncate(tr("ht_search_prompt"), box_w),
                    attrs["dim"],
                )
            y += 1

            top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
            counter = f"{selected_idx + 1}/{view_count}" if view_count else "0/0"
            ht_title = tr("ht_list_title", counter=counter)
            if show_borders:
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    format_box_top(box_w, bstyle, title=ht_title, right_badge=top_scroll),
                    attrs["border"],
                )
            else:
                hdr = f"  {ht_title}"
                gap_t = max(1, box_w - len(hdr) - len(top_scroll))
                safe_addstr(
                    stdscr,
                    y,
                    left,
                    (hdr + (" " * gap_t) + top_scroll)[:box_w],
                    attrs["dim"],
                )
            y += 1

            if not view_count:
                empty_msg = tr("empty_search")
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                safe_addstr(
                    stdscr,
                    y,
                    left + 1,
                    truncate(empty_msg, inner_w).ljust(inner_w),
                    attrs["dim"],
                )
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1
                end_idx = 0
            else:
                end_idx = min(view_count, scroll_offset + visible_items)
                for i in range(scroll_offset, end_idx):
                    rule, label, _desc = options[view_indices[i]]
                    is_sel = i == selected_idx
                    is_direct = rule in active_rules
                    is_covered = is_rule_covered_by_others(rule, active_rules)

                    pointer = format_pointer(pointer_style, is_sel)
                    if is_direct:
                        box_mark = "[x] "
                        status_tag = tr("status_hidden")
                    elif is_covered:
                        box_mark = "[-] "
                        status_tag = tr("status_via_filter")
                    else:
                        box_mark = "[ ] "
                        status_tag = tr("status_visible")

                    avail_name = max(8, inner_w - len(pointer) - len(box_mark) - len(status_tag) - 2)
                    left_part = f"{pointer}{box_mark}{truncate(label, avail_name)}"
                    gap = max(1, inner_w - len(left_part) - len(status_tag) - 1)

                    if show_borders:
                        safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                    if is_sel:
                        row = (left_part + (" " * gap) + status_tag + " ")[:inner_w]
                        safe_addstr(stdscr, y, left + 1, row.ljust(inner_w), attrs["selected"])
                    else:
                        row_attr = attrs["dim"] if (is_direct or is_covered) else attrs["unselected"]
                        if is_direct:
                            tag_attr = attrs["error"]
                        elif is_covered:
                            tag_attr = attrs["dim"]
                        else:
                            tag_attr = attrs["accent"]
                        safe_addstr(stdscr, y, left + 1, left_part, row_attr)
                        safe_addstr(stdscr, y, left + 1 + len(left_part), " " * gap, row_attr)
                        safe_addstr(stdscr, y, left + 1 + len(left_part) + gap, status_tag, tag_attr)
                        safe_addstr(stdscr, y, left + box_w - 2, " ", row_attr)
                    if show_borders:
                        safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                    y += 1

            hidden_below = max(0, view_count - end_idx)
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
            y += 1

            if show_hints:
                if show_borders and y < max_y - 1:
                    safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
                    y += 1
                if y < max_y:
                    if search_mode:
                        hints = tr("ht_hints_search")
                        if box_w < 72:
                            hints = tr("ht_hints_search_short")
                    else:
                        hints = tr("ht_hints_normal")
                        if box_w < 72:
                            hints = tr("ht_hints_normal_short")
                    safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

            stdscr.refresh()

        try:
            raw_key = stdscr.get_wch()
        except curses.error:
            continue
        key = ord(raw_key) if isinstance(raw_key, str) else raw_key

        if key == curses.KEY_RESIZE:
            continue
        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue
        if key == 3:
            raise KeyboardInterrupt

        def _toggle_selected() -> None:
            nonlocal warning_msg
            if not view_count:
                return
            rule = options[view_indices[selected_idx]][0]
            if rule in active_rules:
                active_rules.remove(rule)
                warning_msg = ""
                _sync_rules()
            else:
                candidate = active_rules | {rule}
                if len(resolve_hidden_theme_ids(candidate)) >= len(THEME_ORDER):
                    warning_msg = tr("ht_warn_all")
                else:
                    active_rules.add(rule)
                    warning_msg = ""
                    _sync_rules()

        if search_mode:
            if key == 27:
                search_mode = False
                query = ""
                selected_idx = 0
                scroll_offset = 0
                warning_msg = ""
                continue
            if key in (curses.KEY_ENTER, 10, 13):
                _toggle_selected()
                continue
            if key in (curses.KEY_BACKSPACE, 127, 8):
                query = query[:-1]
                selected_idx = 0
                scroll_offset = 0
                warning_msg = ""
                if not query:
                    search_mode = False
                continue
            if key == 21:  # Ctrl+U
                query = ""
                search_mode = False
                selected_idx = 0
                scroll_offset = 0
                warning_msg = ""
                continue
            if key in (curses.KEY_UP, curses.KEY_DOWN) and view_count:
                if key == curses.KEY_UP:
                    selected_idx = (selected_idx - 1) % view_count
                else:
                    selected_idx = (selected_idx + 1) % view_count
                warning_msg = ""
                continue
            if 32 <= key <= 126 or key >= 160:
                try:
                    ch = chr(key)
                except ValueError:
                    continue
                if ch.isprintable():
                    query += ch
                    selected_idx = 0
                    scroll_offset = 0
                    warning_msg = ""
                continue
            continue

        if key == ord("/"):
            search_mode = True
            query = ""
            selected_idx = 0
            scroll_offset = 0
            warning_msg = ""
            continue
        if key in (ord("q"), ord("Q"), 27):
            return
        if key in (ord("c"), ord("C")):
            if active_rules:
                active_rules.clear()
                warning_msg = ""
                _sync_rules()
            continue
        if key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            _toggle_selected()
            continue
        if view_count:
            if key in (curses.KEY_UP, ord("k"), ord("K")):
                selected_idx = (selected_idx - 1) % view_count
                warning_msg = ""
            elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
                selected_idx = (selected_idx + 1) % view_count
                warning_msg = ""
            elif key in (curses.KEY_HOME, ord("g")):
                selected_idx = 0
                warning_msg = ""
            elif key in (curses.KEY_END, ord("G")):
                selected_idx = view_count - 1
                warning_msg = ""
            elif key == curses.KEY_PPAGE:
                selected_idx = max(0, selected_idx - visible_items)
                warning_msg = ""
            elif key == curses.KEY_NPAGE:
                selected_idx = min(view_count - 1, selected_idx + visible_items)
                warning_msg = ""


def _git_update_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    show_borders: bool,
    pointer_style: str,
    theme_resolver: Callable[[], str] | None = None,
    border_style: str = BORDER_STYLE,
) -> bool:
    """
    Экран ручной проверки обновлений через `git pull`.
    Сетевой запрос выполняется только после входа на этот экран.

    Возвращает True, если обновление изменило файлы и нужен автоперезапуск.
    """
    bstyle = get_border_style(border_style)
    restart_needed = False
    applied_theme = theme_resolver() if theme_resolver is not None else None

    def _render(status_title: str, message: str, msg_attr: int, done: bool) -> None:
        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()
        if max_y < 8 or max_x < 28:
            safe_addstr(stdscr, 0, 0, message, msg_attr)
            stdscr.refresh()
            return

        box_w = min(70, max_x - 2)
        inner_w = box_w - 2
        left = max(1, (max_x - box_w) // 2)
        wrapped = textwrap.wrap(message, width=max(16, inner_w - 4)) or [message]
        total_h = (6 if show_borders else 4) + len(wrapped)
        y = max(0, (max_y - total_h) // 2)

        if show_borders:
            safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, is_header=True), attrs["border"])
            y += 1
            safe_addstr(stdscr, y, left, bstyle.hdr_v_left, attrs["border"])
            safe_addstr(
                stdscr,
                y,
                left + 1,
                truncate(tr("git_banner"), inner_w).ljust(inner_w),
                attrs["accent"],
            )
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.hdr_v_right, attrs["border"])
            y += 1
            safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle, is_header=True), attrs["border"])
            y += 1
        else:
            safe_addstr(
                stdscr,
                y,
                left + 1,
                truncate(tr("git_banner"), inner_w),
                attrs["accent"],
            )
            y += 1

        heading_ptr = format_heading_pointer(pointer_style)
        safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
        safe_addstr(
            stdscr,
            y,
            left + len(heading_ptr),
            truncate(status_title, box_w - len(heading_ptr)),
            attrs["greeting"],
        )
        y += 2

        for line in wrapped:
            safe_addstr(stdscr, y, left + 2, truncate(line, inner_w - 2), msg_attr)
            y += 1

        if done:
            y += 1
            done_hint = (
                tr("git_press_restart")
                if restart_needed
                else tr("git_press_back")
            )
            safe_addstr(stdscr, y, left, truncate(done_hint, box_w), attrs["dim"])

        stdscr.refresh()

    _render(
        tr("git_checking_title"),
        tr("git_checking_msg"),
        attrs["countdown"],
        done=False,
    )

    ok, message, changed = run_git_update()
    restart_needed = ok and changed
    done_title = tr("git_done_ok") if ok else tr("git_done_err")
    _render(
        done_title,
        message,
        attrs["accent"] if ok else attrs["error"],
        done=True,
    )

    timeout_ms = 1000 if theme_resolver is not None else -1
    stdscr.timeout(timeout_ms)
    while True:
        if theme_resolver is not None:
            desired_theme = theme_resolver()
            if desired_theme != applied_theme:
                attrs = init_theme_colors(desired_theme, stdscr)
                applied_theme = desired_theme
                _render(
                    done_title,
                    message,
                    attrs["accent"] if ok else attrs["error"],
                    done=True,
                )
        key = stdscr.getch()
        if key == curses.ERR:
            continue
        if key == curses.KEY_RESIZE:
            _render(
                done_title,
                message,
                attrs["accent"] if ok else attrs["error"],
                done=True,
            )
            continue
        if key == 3:
            raise KeyboardInterrupt
        return restart_needed


def _ascii_style_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    current_style: str,
    custom_text: str,
    show_borders: bool = True,
    pointer_style: str = ">>",
    show_hints: bool = True,
    theme_resolver: Callable[[], str] | None = None,
    border_style: str = BORDER_STYLE,
) -> str | None:
    """
    Экран выбора стиля ASCII-арта с живым предпросмотром логотипа.
    Возвращает выбранный style_id или None при отмене.
    """
    bstyle = get_border_style(border_style)
    styles_list = get_ascii_logo_styles()
    selected_idx = (
        ASCII_LOGO_STYLE_IDS.index(current_style)
        if current_style in ASCII_LOGO_STYLE_IDS
        else 0
    )
    scroll_offset = 0
    timeout_ms = 1000 if theme_resolver is not None else -1
    applied_theme = theme_resolver() if theme_resolver is not None else None
    stdscr.timeout(timeout_ms)

    while True:
        if theme_resolver is not None:
            desired_theme = theme_resolver()
            if desired_theme != applied_theme:
                attrs = init_theme_colors(desired_theme, stdscr)
                applied_theme = desired_theme

        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()

        if max_y < 14 or max_x < 40:
            safe_addstr(stdscr, 0, 0, tr("term_too_small"), attrs["countdown"])
            stdscr.refresh()
            visible_items = 1
        else:
            box_w = min(76, max_x - 2)
            inner_w = box_w - 2
            left = max(1, (max_x - box_w) // 2)

            active_style_id = ASCII_LOGO_STYLE_IDS[selected_idx]
            preview_lines = get_ascii_logo(active_style_id, custom_text)
            preview_h = len(preview_lines) + (2 if show_borders else 0) + 1

            footer_h = (2 if show_borders else 1) if show_hints else 0
            fixed_h = 4 + preview_h + 2 + footer_h
            visible_items = min(len(styles_list), max(1, max_y - fixed_h))

            if selected_idx < scroll_offset:
                scroll_offset = selected_idx
            elif selected_idx >= scroll_offset + visible_items:
                scroll_offset = max(0, selected_idx - visible_items + 1)
            max_scroll = max(0, len(styles_list) - visible_items)
            scroll_offset = max(0, min(scroll_offset, max_scroll))

            total_h = fixed_h + visible_items
            y = max(0, (max_y - total_h) // 2)

            # Заголовок
            title_bar = tr("ascii_style_title")
            if show_borders:
                safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=title_bar, is_header=True), attrs["border"])
            else:
                safe_addstr(stdscr, y, left + max(0, (box_w - len(title_bar)) // 2), title_bar, attrs["accent"])
            y += 2

            # Живой предпросмотр ASCII-арта (центрируем весь блок целиком)
            if show_borders:
                safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=tr("ascii_preview_hdr")), attrs["border"])
                y += 1
            max_logo_w = max((len(line) for line in preview_lines), default=0)
            pad_left = max(0, inner_w - max_logo_w) // 2
            for pline in preview_lines:
                row_text = ((" " * pad_left) + pline)[:inner_w].ljust(inner_w)
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                safe_addstr(stdscr, y, left + 1, row_text, attrs["accent"])
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1
            if show_borders:
                safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle), attrs["border"])
                y += 1
            y += 1

            # Список стилей
            if show_borders:
                top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
                safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=tr("ascii_choose_style"), right_badge=top_scroll), attrs["border"])
            y += 1

            end_idx = min(len(styles_list), scroll_offset + visible_items)
            for i in range(scroll_offset, end_idx):
                _sid, sname, sdesc = styles_list[i]
                is_sel = i == selected_idx
                ptr = format_pointer(pointer_style, is_sel)
                left_part = f"{ptr}{sname}"
                right_part = truncate(sdesc, max(0, inner_w - len(left_part) - 3))
                gap = max(1, inner_w - len(left_part) - len(right_part) - 1)
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                if is_sel:
                    row = (left_part + (" " * gap) + right_part + " ")[:inner_w].ljust(inner_w)
                    safe_addstr(stdscr, y, left + 1, row, attrs["selected"])
                else:
                    safe_addstr(stdscr, y, left + 1, left_part, attrs["unselected"])
                    safe_addstr(stdscr, y, left + 1 + len(left_part), " " * gap, attrs["unselected"])
                    safe_addstr(stdscr, y, left + 1 + len(left_part) + gap, right_part, attrs["dim"])
                    safe_addstr(stdscr, y, left + box_w - 2, " ", attrs["unselected"])
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 1

            if show_borders:
                hidden_below = len(styles_list) - end_idx
                bot_scroll = f" v +{hidden_below} " if hidden_below > 0 else ""
                safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle, right_badge=bot_scroll), attrs["border"])
                y += 1

            if show_hints and y < max_y:
                hints = tr("ascii_style_hints")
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
        if key in (ord("q"), ord("Q"), 27):
            return None
        if key in (curses.KEY_ENTER, 10, 13):
            return ASCII_LOGO_STYLE_IDS[selected_idx]
        if key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(styles_list)
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(styles_list)
        elif key == curses.KEY_HOME:
            selected_idx = 0
        elif key == curses.KEY_END:
            selected_idx = len(styles_list) - 1


def _custom_ascii_text_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    current_text: str,
    show_borders: bool = True,
    show_hints: bool = True,
    theme_resolver: Callable[[], str] | None = None,
    border_style: str = BORDER_STYLE,
) -> str | None:
    """
    Экран ввода пользовательского текста для генерации ASCII-арта
    с живым предпросмотром результата в реальном времени.
    """
    bstyle = get_border_style(border_style)
    text = (current_text or ASCII_CUSTOM_TEXT).strip()[:ASCII_CUSTOM_MAX_LEN]
    timeout_ms = 1000 if theme_resolver is not None else -1
    applied_theme = theme_resolver() if theme_resolver is not None else None
    stdscr.timeout(timeout_ms)
    try:
        curses.curs_set(1)
    except curses.error:
        pass

    try:
        while True:
            if theme_resolver is not None:
                desired_theme = theme_resolver()
                if desired_theme != applied_theme:
                    attrs = init_theme_colors(desired_theme, stdscr)
                    applied_theme = desired_theme

            stdscr.erase()
            max_y, max_x = stdscr.getmaxyx()

            if max_y < 14 or max_x < 40:
                safe_addstr(stdscr, 0, 0, tr("ascii_custom_short") + text, attrs["greeting"])
                stdscr.refresh()
            else:
                box_w = min(76, max_x - 2)
                inner_w = box_w - 2
                left = max(1, (max_x - box_w) // 2)

                preview_lines = render_custom_text(text)
                total_h = 15
                y = max(0, (max_y - total_h) // 2)

                title_bar = tr("ascii_custom_title")
                if show_borders:
                    safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=title_bar, is_header=True), attrs["border"])
                else:
                    safe_addstr(stdscr, y, left + max(0, (box_w - len(title_bar)) // 2), title_bar, attrs["accent"])
                y += 2

                # Предпросмотр (центрируем весь блок целиком)
                if show_borders:
                    safe_addstr(stdscr, y, left, format_box_top(box_w, bstyle, title=tr("ascii_preview_hdr")), attrs["border"])
                    y += 1
                max_logo_w = max((len(line) for line in preview_lines), default=0)
                pad_left = max(0, inner_w - max_logo_w) // 2
                for pline in preview_lines:
                    row_text = ((" " * pad_left) + pline)[:inner_w].ljust(inner_w)
                    if show_borders:
                        safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                    safe_addstr(stdscr, y, left + 1, row_text, attrs["accent"])
                    if show_borders:
                        safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                    y += 1
                if show_borders:
                    safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle), attrs["border"])
                    y += 1
                y += 1

                # Поле ввода
                prompt_lbl = (
                    tr("ascii_custom_prompt", max_len=ASCII_CUSTOM_MAX_LEN)
                    + f"[{len(text)}/{ASCII_CUSTOM_MAX_LEN}]"
                )
                safe_addstr(stdscr, y, left, truncate(prompt_lbl, box_w), attrs["greeting"])
                y += 1

                input_y = y
                input_prefix = " > "
                field_text = input_prefix + text
                if show_borders:
                    safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
                safe_addstr(stdscr, y, left + 1, field_text[:inner_w].ljust(inner_w), attrs["selected"])
                if show_borders:
                    safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
                y += 2

                if show_hints and y < max_y:
                    hints = tr("ascii_custom_hints")
                    safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

                cursor_x = min(left + 1 + len(field_text), left + box_w - 2)
                try:
                    stdscr.move(input_y, cursor_x)
                except curses.error:
                    pass
                stdscr.refresh()

            try:
                ch = stdscr.get_wch()
            except curses.error:
                continue

            if ch == curses.KEY_RESIZE:
                continue
            if ch in ("\x03", 3):
                raise KeyboardInterrupt
            if ch in ("\x1b", 27):
                decoded = decode_escape_sequence(stdscr, timeout_ms)
                if decoded == 27:
                    return None
                continue
            if ch in ("\n", "\r", 10, 13, curses.KEY_ENTER):
                cleaned = text.strip()
                return cleaned if cleaned else ASCII_CUSTOM_TEXT
            if ch in (curses.KEY_BACKSPACE, "\b", "\x7f", 127, 8):
                text = text[:-1]
            elif ch in ("\x15", 21):  # Ctrl+U — очистить
                text = ""
            elif isinstance(ch, str) and ch.isprintable() and len(text) < ASCII_CUSTOM_MAX_LEN:
                text += ch
    finally:
        try:
            curses.curs_set(0)
        except curses.error:
            pass


def _theme_schedule_screen(
    stdscr: "curses.window",
    attrs: dict[str, int],
    result: dict[str, Any],
    apply_and_save: Callable[[], None],
    show_borders: bool = True,
    pointer_style: str = ">>",
    show_hints: bool = True,
    border_style: str = BORDER_STYLE,
) -> None:
    """
    Экран расписания тем по времени.

    Список: переключатель «Вкл/Выкл», 24 часа (00:00…23:00 или 12ч с AM/PM),
    готовые пресеты и строка сброса. На каждом часе [Enter] открывает выбор
    темы с живым предпросмотром («Без изменений», «Установленная тема в
    приложении», случайные режимы и конкретные темы).
    Изменения сохраняются сразу, а тема экрана обновляется в реальном времени.
    [Esc/q] — назад в настройки.
    """
    selected_idx = 0
    scroll_offset = 0
    timeout_ms = 1000
    stdscr.timeout(timeout_ms)
    applied_theme = effective_theme_id(result)

    def _refresh_live_theme() -> None:
        nonlocal attrs, applied_theme
        desired = effective_theme_id(result)
        if desired != applied_theme:
            attrs = init_theme_colors(desired, stdscr)
            applied_theme = desired

    def build_schedule_rows() -> list[dict[str, Any]]:
        enabled = bool(result.get("theme_schedule_enabled", False))
        schedule = result.get("theme_schedule", {})
        time_fmt = str(result.get("time_format", TIME_FORMAT))
        now_hour = datetime.now().hour
        presets = get_theme_schedule_presets()
        rows: list[dict[str, Any]] = [
            {
                "kind": "toggle",
                "label": tr("sched_toggle_label"),
                "value": tr("yes") if enabled else tr("no"),
                "enabled": True,
            },
            {
                "kind": "presets",
                "label": tr("sched_presets_label"),
                "value": tr("sched_presets_value", count=len(presets)),
                "enabled": True,
            },
        ]
        for hour in range(24):
            spec = schedule.get(str(hour), "")
            label = format_hour_label(hour, time_fmt)
            if hour == now_hour:
                label += tr("sched_now_suffix")
            rows.append(
                {
                    "kind": "hour",
                    "hour": hour,
                    "label": label,
                    "value": theme_spec_name(spec),
                    "enabled": True,
                }
            )
        rows.append(
            {
                "kind": "clear",
                "label": tr("sched_clear_label"),
                "value": "Enter",
                "enabled": True,
            }
        )
        return rows

    def pick_theme_for_hour(hour: int) -> None:
        nonlocal attrs, applied_theme
        schedule = result.setdefault("theme_schedule", {})
        cur_spec = schedule.get(str(hour), "")
        base_theme = str(result.get("theme", DEFAULT_THEME))
        hidden_themes = result.get("hidden_themes", [])
        time_fmt = str(result.get("time_format", TIME_FORMAT))
        hour_label = format_hour_label(hour, time_fmt)

        # Пункты: «Без изменений» → «Установленная тема в приложении» →
        # случайные режимы (если не скрыты) → видимые конкретные темы.
        options = build_theme_picker_options(
            include_unset=True,
            include_app_theme=True,
            hidden_themes=hidden_themes,
            app_theme_spec=base_theme,
        )
        specs = [opt[0] for opt in options]
        items = [(opt[1], opt[2]) for opt in options]

        # Живой предпросмотр: случайные темы разрешаем с привязкой к редактиру-
        # емому часу; «Установленная тема в приложении» показывает основную тему;
        # «Без изменений» — тему, унаследованную от предыдущего назначенного часа.
        now = datetime.now()
        anchor = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        base_resolved = resolve_theme_spec(base_theme, anchor, hidden_themes=hidden_themes)
        inherit_schedule = {k: v for k, v in schedule.items() if k != str(hour)}
        inherit_preview = resolve_schedule_for_hour(
            inherit_schedule,
            hour,
            now,
            fallback=base_resolved,
            hidden_themes=hidden_themes,
        )
        preview_ids = [
            (
                inherit_preview
                if spec == ""
                else (
                    base_resolved
                    if spec == APP_THEME_SPEC
                    else resolve_theme_spec(spec, anchor, hidden_themes=hidden_themes)
                )
            )
            for spec in specs
        ]
        init_idx = specs.index(cur_spec) if cur_spec in specs else 0

        action, idx = _prompt_step(
            stdscr=stdscr,
            theme_id=effective_theme_id(result),
            step_label=tr("sched_hour_step", hour=hour_label),
            title=tr("sched_hour_title", hour=hour_label),
            subtitle=tr("sched_hour_subtitle"),
            items=items,
            initial_idx=init_idx,
            is_theme_step=True,
            can_go_back=True,
            show_borders=show_borders,
            pointer_style=pointer_style,
            show_hints=show_hints,
            preview_theme_ids=preview_ids,
            searchable=True,
            border_style=border_style,
        )
        if action == "ok":
            chosen = specs[idx]
            if chosen:
                schedule[str(hour)] = chosen
            else:
                schedule.pop(str(hour), None)
            apply_and_save()
        # Возвращаем актуальную палитру (с учётом расписания по времени!).
        applied_theme = effective_theme_id(result)
        attrs = init_theme_colors(applied_theme, stdscr)
        stdscr.timeout(timeout_ms)

    def pick_preset() -> None:
        nonlocal attrs, applied_theme
        presets = get_theme_schedule_presets()
        preset_items = [(name, desc) for name, desc, _sched in presets]
        action, idx = _prompt_step(
            stdscr=stdscr,
            theme_id=effective_theme_id(result),
            step_label=tr("sched_presets_step"),
            title=tr("sched_presets_title"),
            subtitle=tr("sched_presets_subtitle"),
            items=preset_items,
            initial_idx=0,
            can_go_back=True,
            show_borders=show_borders,
            pointer_style=pointer_style,
            show_hints=show_hints,
            theme_resolver=lambda: effective_theme_id(result),
            border_style=border_style,
        )
        if action == "ok":
            _name, _desc, preset_sched = presets[idx]
            result["theme_schedule"] = dict(preset_sched)
            result["theme_schedule_enabled"] = True
            apply_and_save()
        applied_theme = effective_theme_id(result)
        attrs = init_theme_colors(applied_theme, stdscr)
        stdscr.timeout(timeout_ms)

    while True:
        _refresh_live_theme()
        rows = build_schedule_rows()
        selected_idx = max(0, min(selected_idx, len(rows) - 1))
        enabled = bool(result.get("theme_schedule_enabled", False))
        schedule = result.get("theme_schedule", {})
        assigned = len(schedule) if isinstance(schedule, dict) else 0

        visible_items = _draw_settings_box(
            stdscr=stdscr,
            attrs=attrs,
            rows=rows,
            selected_idx=selected_idx,
            scroll_offset=scroll_offset,
            show_borders=show_borders,
            pointer_style=pointer_style,
            show_hints=show_hints,
            banner_left=tr("sched_banner"),
            banner_right=f"[{tr('on')}] " if enabled else f"[{tr('off')}] ",
            heading=tr("sched_heading"),
            subtitle=tr("sched_subtitle", assigned=assigned),
            list_title_base=tr("sched_list_title"),
            hints=tr("sched_hints"),
            border_style=border_style,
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
        if key == 3:
            raise KeyboardInterrupt
        if key in (ord("q"), ord("Q"), 27):
            return

        current = rows[selected_idx]
        kind = current["kind"]

        if key in (curses.KEY_ENTER, 10, 13):
            if kind == "toggle":
                result["theme_schedule_enabled"] = not enabled
                apply_and_save()
                _refresh_live_theme()
            elif kind == "presets":
                pick_preset()
            elif kind == "clear":
                result["theme_schedule"] = {}
                apply_and_save()
                _refresh_live_theme()
            elif kind == "hour":
                pick_theme_for_hour(current["hour"])
            continue

        if key == ord(" "):
            if kind == "toggle":
                result["theme_schedule_enabled"] = not enabled
                apply_and_save()
                _refresh_live_theme()
            continue

        if key in (curses.KEY_UP, ord("k"), ord("K")):
            selected_idx = (selected_idx - 1) % len(rows)
        elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
            selected_idx = (selected_idx + 1) % len(rows)
        elif key in (curses.KEY_HOME, ord("g")):
            selected_idx = 0
        elif key in (curses.KEY_END, ord("G")):
            selected_idx = len(rows) - 1
        elif key == curses.KEY_PPAGE:
            selected_idx = max(0, selected_idx - visible_items)
        elif key == curses.KEY_NPAGE:
            selected_idx = min(len(rows) - 1, selected_idx + visible_items)

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)


def _pam_hook_installed() -> bool:
    """
    Стоит ли в /etc/pam.d/greetd хук pam_nopasswd.py.

    Без него greetd спрашивает пароль всегда, даже при выключенной настройке:
    пароль запрашивает именно демон, а не botyaradm.
    """
    try:
        from pathlib import Path

        pam_file = Path("/etc/pam.d/greetd")
        return pam_file.is_file() and "pam_nopasswd.py" in pam_file.read_text(
            encoding="utf-8", errors="replace"
        )
    except Exception:
        return False


def _bool_label(value: bool) -> str:
    return tr("yes") if value else tr("no")


def _timeout_label(seconds: int) -> str:
    if seconds <= 0:
        return tr("off")
    return tr("sec_short", n=seconds)


def _settings_main(
    stdscr: "curses.window",
    users: list[str],
    result: dict[str, Any],
    available_sessions: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Цикл интерактивного меню настроек. Возвращает (уже сохранённый) result."""
    set_language(result.get("language"))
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

    multi_user = len(users) > 1
    sessions_list = available_sessions or []
    has_git = is_git_repo()
    pointer_symbols = [sym for sym, _desc in POINTER_STYLES]
    lang_codes = list(SUPPORTED_LANGUAGES)

    bool_keys = {
        "show_seconds",
        "show_borders",
        "show_ascii_logo",
        "show_status_bar",
        "show_greeting",
        "show_session_type",
        "show_last_marker",
        "show_hints",
        "ask_user_always",
        "require_password",
    }

    def build_rows() -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        cur_lang = str(result.get("language", DEFAULT_LANGUAGE))
        hidden_list = result.get("hidden_sessions", [])
        hidden_count = len(hidden_list) if isinstance(hidden_list, list) else 0
        hidden_themes_rules = result.get("hidden_themes", [])
        time_fmt = str(result.get("time_format", TIME_FORMAT))
        pointer_sym = str(result.get("pointer_style", POINTER_STYLE))
        timeout_val = int(result.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))

        theme_row: dict[str, Any] = {
            "key": "theme",
            "label": tr("opt_theme"),
            # «Gruvbox Dark (Tokyo Night Storm)»: тема приложения + тема по времени
            "value": theme_display_name(result),
            "enabled": True,
            "wide_value": True,
        }
        rows.append(theme_row)
        sched_enabled = bool(result.get("theme_schedule_enabled", False))
        sched_map = result.get("theme_schedule", {})
        sched_count = len(sched_map) if isinstance(sched_map, dict) else 0
        if sched_enabled:
            sched_value = tr("opt_theme_schedule_on", count=sched_count)
        else:
            sched_value = tr("off")
        rows.append(
            {
                "key": "theme_schedule",
                "label": tr("opt_theme_schedule"),
                "value": sched_value,
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "hidden_themes",
                "label": tr("opt_hidden_themes"),
                "value": format_hidden_themes_summary(hidden_themes_rules),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "language",
                "label": tr("opt_language"),
                "value": LANGUAGE_NAMES.get(cur_lang, cur_lang),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "time_format",
                "label": tr("opt_time_format"),
                "value": tr("opt_time_12h") if time_fmt == "12h" else tr("opt_time_24h"),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_seconds",
                "label": tr("opt_show_seconds"),
                "value": _bool_label(bool(result.get("show_seconds", True))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_borders",
                "label": tr("opt_show_borders"),
                "value": _bool_label(bool(result.get("show_borders", SHOW_BORDERS))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "border_style",
                "label": tr("opt_border_style"),
                "value": get_border_style_name(str(result.get("border_style", BORDER_STYLE))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "pointer_style",
                "label": tr("opt_pointer_style"),
                "value": pointer_sym,
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "hidden_sessions",
                "label": tr("opt_hidden_sessions"),
                "value": tr("hidden_n", n=hidden_count) if hidden_count > 0 else tr("all_shown"),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_ascii_logo",
                "label": tr("opt_show_ascii_logo"),
                "value": _bool_label(bool(result.get("show_ascii_logo", True))),
                "enabled": True,
            }
        )
        cur_logo_style = str(result.get("ascii_logo_style", ASCII_LOGO_STYLE))
        rows.append(
            {
                "key": "ascii_logo_style",
                "label": tr("opt_ascii_logo_style"),
                "value": get_ascii_style_name(cur_logo_style),
                "enabled": bool(result.get("show_ascii_logo", True)),
            }
        )
        cur_custom_text = str(result.get("ascii_custom_text", ASCII_CUSTOM_TEXT))
        rows.append(
            {
                "key": "ascii_custom_text",
                "label": tr("opt_ascii_custom_text"),
                "value": f"«{cur_custom_text}»",
                "enabled": bool(result.get("show_ascii_logo", True)),
            }
        )
        rows.append(
            {
                "key": "show_status_bar",
                "label": tr("opt_show_status_bar"),
                "value": _bool_label(bool(result.get("show_status_bar", True))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_greeting",
                "label": tr("opt_show_greeting"),
                "value": _bool_label(bool(result.get("show_greeting", True))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_session_type",
                "label": tr("opt_show_session_type"),
                "value": _bool_label(bool(result.get("show_session_type", True))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_last_marker",
                "label": tr("opt_show_last_marker", marker=get_last_marker()),
                "value": _bool_label(bool(result.get("show_last_marker", True))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "show_hints",
                "label": tr("opt_show_hints"),
                "value": _bool_label(bool(result.get("show_hints", SHOW_HINTS))),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "auto_select_timeout",
                "label": tr("opt_auto_select_timeout"),
                "value": _timeout_label(timeout_val),
                "enabled": True,
            }
        )
        if multi_user:
            rows.append(
                {
                    "key": "ask_user_always",
                    "label": tr("opt_ask_user_always"),
                    "value": _bool_label(bool(result.get("ask_user_always", False))),
                    "enabled": True,
                }
            )
            ask_always = bool(result.get("ask_user_always", False))
            rows.append(
                {
                    "key": "default_user",
                    "label": tr("opt_default_user"),
                    "value": "—" if ask_always else str(result.get("default_user", users[0])),
                    "enabled": not ask_always,
                }
            )
        rows.append(
            {
                "key": "require_password",
                "label": tr("opt_require_password"),
                "value": _bool_label(bool(result.get("require_password", False)))
                + (
                    ""
                    if bool(result.get("require_password", False)) or _pam_hook_installed()
                    else f"  ({tr('opt_require_password_hook_missing')})"
                ),
                "enabled": True,
            }
        )
        rows.append(
            {
                "key": "git_update",
                "label": tr("opt_git_update"),
                "value": tr("opt_git_press_enter") if has_git else tr("opt_git_no_repo"),
                "enabled": has_git,
            }
        )
        rows.append(
            {
                "key": "reset_defaults",
                "label": tr("opt_reset_defaults"),
                "value": "Enter",
                "enabled": True,
            }
        )
        return rows

    selected_idx = 0
    scroll_offset = 0
    query = ""
    search_mode = False

    resolve_live_theme = lambda: effective_theme_id(result)
    applied_theme = resolve_live_theme()
    attrs = init_theme_colors(applied_theme, stdscr)

    def sync_live_theme(force: bool = False) -> None:
        nonlocal attrs, applied_theme
        desired = resolve_live_theme()
        if force or desired != applied_theme:
            attrs = init_theme_colors(desired, stdscr)
            applied_theme = desired

    def apply_and_save() -> None:
        save_settings(result)

    while True:
        if result.get("__restart__"):
            return result
        sync_live_theme()
        all_rows = build_rows()
        if query:
            corpus = [(r["label"], r["value"]) for r in all_rows]
            view_indices = filter_indices(query, corpus)
            rows = [all_rows[i] for i in view_indices]
        else:
            rows = all_rows
        row_count = len(rows)
        selected_idx = max(0, min(selected_idx, row_count - 1)) if row_count else 0
        cur_borders = bool(result.get("show_borders", SHOW_BORDERS))
        cur_border_style = str(result.get("border_style", BORDER_STYLE))
        cur_pointer = str(result.get("pointer_style", POINTER_STYLE))
        cur_hints = bool(result.get("show_hints", SHOW_HINTS))

        visible_items = _draw_settings_box(
            stdscr=stdscr,
            attrs=attrs,
            rows=rows,
            selected_idx=selected_idx,
            scroll_offset=scroll_offset,
            show_borders=cur_borders,
            pointer_style=cur_pointer,
            show_hints=cur_hints,
            searchable=True,
            search_mode=search_mode,
            search_query=query,
            border_style=cur_border_style,
        )

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)

        try:
            raw_key = stdscr.get_wch()
        except curses.error:
            continue
        key = ord(raw_key) if isinstance(raw_key, str) else raw_key

        if key == curses.KEY_RESIZE:
            continue

        if key == 27:
            key = decode_escape_sequence(stdscr, timeout_ms)
            if key == curses.ERR:
                continue

        if key == 3:
            raise KeyboardInterrupt

        def cycle_value(direction: int = 1) -> None:
            if not row_count:
                return
            current = rows[selected_idx]
            cur_key = current["key"]
            if not current["enabled"]:
                return
            if cur_key in bool_keys:
                result[cur_key] = not bool(result.get(cur_key, False))
                if cur_key == "ask_user_always" and result[cur_key] and result.get("default_user") not in users:
                    result["default_user"] = users[0]
                apply_and_save()
            elif cur_key == "theme_schedule":
                result["theme_schedule_enabled"] = not bool(
                    result.get("theme_schedule_enabled", False)
                )
                apply_and_save()
                sync_live_theme()
            elif cur_key == "language":
                cur_l = str(result.get("language", DEFAULT_LANGUAGE))
                idx = lang_codes.index(cur_l) if cur_l in lang_codes else 0
                new_lang = lang_codes[(idx + direction) % len(lang_codes)]
                result["language"] = new_lang
                set_language(new_lang)
                apply_and_save()
            elif cur_key == "time_format":
                result["time_format"] = "12h" if result.get("time_format", TIME_FORMAT) == "24h" else "24h"
                apply_and_save()
            elif cur_key == "pointer_style":
                cur_sym = str(result.get("pointer_style", POINTER_STYLE))
                idx = pointer_symbols.index(cur_sym) if cur_sym in pointer_symbols else 0
                result["pointer_style"] = pointer_symbols[(idx + direction) % len(pointer_symbols)]
                apply_and_save()
            elif cur_key == "border_style":
                cur_bs = str(result.get("border_style", BORDER_STYLE))
                idx = BORDER_STYLE_IDS.index(cur_bs) if cur_bs in BORDER_STYLE_IDS else 0
                result["border_style"] = BORDER_STYLE_IDS[(idx + direction) % len(BORDER_STYLE_IDS)]
                apply_and_save()
            elif cur_key == "ascii_logo_style":
                cur_st = str(result.get("ascii_logo_style", ASCII_LOGO_STYLE))
                idx = ASCII_LOGO_STYLE_IDS.index(cur_st) if cur_st in ASCII_LOGO_STYLE_IDS else 0
                result["ascii_logo_style"] = ASCII_LOGO_STYLE_IDS[
                    (idx + direction) % len(ASCII_LOGO_STYLE_IDS)
                ]
                apply_and_save()
            elif cur_key == "auto_select_timeout":
                cur_t = int(result.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))
                idx = (
                    AUTO_SELECT_TIMEOUT_OPTIONS.index(cur_t)
                    if cur_t in AUTO_SELECT_TIMEOUT_OPTIONS
                    else 0
                )
                result["auto_select_timeout"] = AUTO_SELECT_TIMEOUT_OPTIONS[
                    (idx + direction) % len(AUTO_SELECT_TIMEOUT_OPTIONS)
                ]
                apply_and_save()

        def activate_current() -> None:
            if not row_count:
                return
            current = rows[selected_idx]
            cur_key = current["key"]
            if not current["enabled"]:
                return
            if cur_key in bool_keys or cur_key in ("time_format", "auto_select_timeout"):
                cycle_value(1)
                return
            if cur_key == "language":
                cur_l = str(result.get("language", DEFAULT_LANGUAGE))
                init_idx = lang_codes.index(cur_l) if cur_l in lang_codes else 0
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=resolve_live_theme(),
                    step_label=tr("lang_step_label"),
                    title=tr("lang_title"),
                    subtitle=tr("lang_subtitle"),
                    items=[(name, desc) for _code, name, desc in LANGUAGE_OPTIONS],
                    initial_idx=init_idx,
                    can_go_back=True,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if action == "ok":
                    new_lang = lang_codes[idx]
                    result["language"] = new_lang
                    set_language(new_lang)
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "border_style":
                cur_bs = str(result.get("border_style", BORDER_STYLE))
                init_idx = BORDER_STYLE_IDS.index(cur_bs) if cur_bs in BORDER_STYLE_IDS else 0
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=resolve_live_theme(),
                    step_label=tr("border_step_label"),
                    title=tr("border_title"),
                    subtitle=tr("border_subtitle"),
                    items=[(name, desc) for _bid, name, desc in get_border_styles()],
                    initial_idx=init_idx,
                    can_go_back=True,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                    preview_border_styles=list(BORDER_STYLE_IDS),
                )
                if action == "ok":
                    result["border_style"] = BORDER_STYLE_IDS[idx]
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "pointer_style":
                cur_sym = str(result.get("pointer_style", POINTER_STYLE))
                init_idx = pointer_symbols.index(cur_sym) if cur_sym in pointer_symbols else 0
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=resolve_live_theme(),
                    step_label=tr("pointer_step_label"),
                    title=tr("pointer_title"),
                    subtitle=tr("pointer_subtitle"),
                    items=get_pointer_styles(),
                    initial_idx=init_idx,
                    can_go_back=True,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if action == "ok":
                    result["pointer_style"] = pointer_symbols[idx]
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "ascii_logo_style":
                chosen_style = _ascii_style_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    current_style=str(result.get("ascii_logo_style", ASCII_LOGO_STYLE)),
                    custom_text=str(result.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if chosen_style is not None:
                    result["ascii_logo_style"] = chosen_style
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "ascii_custom_text":
                new_text = _custom_ascii_text_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    current_text=str(result.get("ascii_custom_text", ASCII_CUSTOM_TEXT)),
                    show_borders=cur_borders,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if new_text is not None:
                    result["ascii_custom_text"] = new_text
                    result["ascii_logo_style"] = "custom"
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "hidden_sessions":
                cur_hidden = set(result.get("hidden_sessions", []))
                updated = _hidden_sessions_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    available_sessions=sessions_list,
                    hidden_set=cur_hidden,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                result["hidden_sessions"] = updated
                apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "hidden_themes":
                _hidden_themes_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    result=result,
                    apply_and_save=apply_and_save,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    border_style=cur_border_style,
                )
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "theme":
                prev_theme = str(result.get("theme", DEFAULT_THEME))
                hidden_themes = result.get("hidden_themes", [])
                # Случайные режимы (если не скрыты) + видимые конкретные темы.
                options = build_theme_picker_options(
                    include_unset=False,
                    hidden_themes=hidden_themes,
                )
                specs = [opt[0] for opt in options]
                theme_items = [(opt[1], opt[2]) for opt in options]
                preview_ids = [
                    resolve_theme_spec(spec, hidden_themes=hidden_themes)
                    for spec in specs
                ]
                init_idx = specs.index(prev_theme) if prev_theme in specs else 0
                visible_count = len(get_visible_theme_ids(hidden_themes))
                theme_word = plural(visible_count, "тема", "темы", "тем", "theme", "themes")
                theme_sub = (
                    tr("theme_sub_no_rand", count=visible_count, word=theme_word)
                    if are_random_themes_hidden(hidden_themes)
                    else tr("theme_sub_with_rand", count=visible_count, word=theme_word)
                )
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=resolve_live_theme(),
                    step_label=tr("theme_step_label"),
                    title=tr("theme_title"),
                    subtitle=theme_sub,
                    items=theme_items,
                    initial_idx=init_idx,
                    is_theme_step=True,
                    can_go_back=True,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    preview_theme_ids=preview_ids,
                    searchable=True,
                    border_style=cur_border_style,
                )
                if action == "ok":
                    result["theme"] = specs[idx]
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "theme_schedule":
                _theme_schedule_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    result=result,
                    apply_and_save=apply_and_save,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    border_style=cur_border_style,
                )
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "default_user":
                cur_def = str(result.get("default_user", users[0]))
                init_idx = users.index(cur_def) if cur_def in users else 0
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=resolve_live_theme(),
                    step_label=tr("default_user_step_label"),
                    title=tr("default_user_title"),
                    subtitle=tr("default_user_subtitle"),
                    items=[(u, tr("system_user")) for u in users],
                    initial_idx=init_idx,
                    can_go_back=True,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    show_hints=cur_hints,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if action == "ok":
                    result["default_user"] = users[idx]
                    apply_and_save()
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "git_update":
                restart_needed = _git_update_screen(
                    stdscr=stdscr,
                    attrs=attrs,
                    show_borders=cur_borders,
                    pointer_style=cur_pointer,
                    theme_resolver=resolve_live_theme,
                    border_style=cur_border_style,
                )
                if restart_needed:
                    # Служебный флаг: main.py перезапустит процесс после выхода
                    # из curses. В settings.json не сохраняется (нормализация
                    # оставляет только известные ключи).
                    result["__restart__"] = True
                sync_live_theme(force=True)
                stdscr.timeout(timeout_ms)
                return
            if cur_key == "reset_defaults":
                defaults = default_settings()
                defaults["setup_completed"] = True
                if users and defaults.get("default_user") not in users:
                    defaults["default_user"] = users[0]
                result.clear()
                result.update(defaults)
                set_language(result.get("language"))
                apply_and_save()
                sync_live_theme(force=True)
                return

        # ─── Режим поиска по настройкам (/) ────────────
        if search_mode:
            if key == 27:
                search_mode = False
                query = ""
                selected_idx = 0
                scroll_offset = 0
                continue
            if key in (curses.KEY_ENTER, 10, 13):
                activate_current()
                continue
            if key in (curses.KEY_BACKSPACE, 127, 8):
                query = query[:-1]
                selected_idx = 0
                scroll_offset = 0
                if not query:
                    search_mode = False
                continue
            if key == 21:  # Ctrl+U
                query = ""
                search_mode = False
                selected_idx = 0
                scroll_offset = 0
                continue
            if key in (curses.KEY_UP, curses.KEY_DOWN) and row_count:
                if key == curses.KEY_UP:
                    selected_idx = (selected_idx - 1) % row_count
                else:
                    selected_idx = (selected_idx + 1) % row_count
                continue
            if key == curses.KEY_LEFT:
                cycle_value(-1)
                continue
            if key == curses.KEY_RIGHT:
                cycle_value(1)
                continue
            if 32 <= key <= 126 or key >= 160:
                try:
                    ch = chr(key)
                except ValueError:
                    continue
                if ch.isprintable():
                    query += ch
                    selected_idx = 0
                    scroll_offset = 0
                continue
            continue

        # ─── Обычный режим ─────────────────────────────
        if key == ord("/"):
            search_mode = True
            query = ""
            selected_idx = 0
            scroll_offset = 0
            continue

        if key in (ord("q"), ord("Q"), 27):
            return result

        if key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            activate_current()
            continue

        if key == curses.KEY_LEFT:
            cycle_value(-1)
            continue
        if key == curses.KEY_RIGHT:
            cycle_value(1)
            continue

        if ord("1") <= key <= ord("9"):
            idx = key - ord("1")
            if idx < row_count:
                selected_idx = idx
                activate_current()
            continue
        if key == ord("0") and row_count >= 10:
            selected_idx = 9
            activate_current()
            continue

        if row_count:
            if key in (curses.KEY_UP, ord("k"), ord("K")):
                selected_idx = (selected_idx - 1) % row_count
            elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
                selected_idx = (selected_idx + 1) % row_count
            elif key in (curses.KEY_HOME, ord("g")):
                selected_idx = 0
            elif key in (curses.KEY_END, ord("G")):
                selected_idx = row_count - 1
            elif key == curses.KEY_PPAGE:
                selected_idx = max(0, selected_idx - visible_items)
            elif key == curses.KEY_NPAGE:
                selected_idx = min(row_count - 1, selected_idx + visible_items)

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)


def run_settings_menu(
    users: list[str],
    current_settings: dict[str, Any] | None = None,
    available_sessions: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """
    Открывает полноценное меню настроек.

    Изменения применяются и сохраняются в settings.json сразу.
    Возвращает актуальный словарь настроек.
    """
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    result = dict(current_settings) if current_settings else default_settings()
    if not users:
        users = [str(result.get("default_user", "user"))]

    def _wrapped(stdscr: "curses.window") -> dict[str, Any]:
        try:
            return _settings_main(stdscr, users, result, available_sessions)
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
