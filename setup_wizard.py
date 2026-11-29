"""
setup_wizard.py — Интерактивный мастер первоначальной настройки botyaradm на curses.

Шаги:
  1. (Если > 1 пользователя) Всегда ли спрашивать пользователя при запуске
     (и выбор пользователя по умолчанию, если «Нет»; при 1 пользователе — автовыбор)
  2. Запрашивать ли системный пароль при входе
  3. Выбор цветовой темы оформления (39 тем с мгновенным живым предпросмотром)
"""

import curses
import locale
import time
from collections.abc import Callable
from typing import Any

from config import BORDER_STYLE, DEFAULT_LANGUAGE, POINTER_STYLE, SHOW_BORDERS, SHOW_HINTS
from fuzzy_search import filter_indices
from i18n import (
    LANGUAGE_OPTIONS,
    get_language,
    get_last_marker,
    plural,
    set_language,
    tr,
)
from settings import default_settings, save_settings
from themes import (
    THEME_ORDER,
    THEMES,
    are_random_themes_hidden,
    build_theme_picker_options,
    effective_theme_id,
    get_theme,
    get_visible_theme_ids,
    init_theme_colors,
    reset_tty_palette,
    resolve_theme_spec,
)

THEME_PREVIEW_DEBOUNCE_SEC = 0.15
from tui_utils import (
    decode_escape_sequence,
    format_box_bottom,
    format_box_top,
    format_heading_pointer,
    format_pointer,
    format_sep_line,
    get_border_style,
    get_border_style_name,
    safe_addstr,
    truncate,
)


def _draw_wizard_box(
    stdscr: "curses.window",
    attrs: dict[str, int],
    step_label: str,
    title: str,
    subtitle: str | None,
    items: list[tuple[str, str]],
    selected_idx: int,
    scroll_offset: int,
    preview_theme_id: str | None = None,
    can_go_back: bool = False,
    show_borders: bool = True,
    pointer_style: str = ">>",
    show_hints: bool = True,
    searchable: bool = False,
    search_mode: bool = False,
    search_query: str = "",
    border_style: str = BORDER_STYLE,
    is_theme_step: bool | None = None,
    preview_border_label: str | None = None,
) -> int:
    """Отрисовывает экран мастера настройки. Возвращает число видимых строк."""
    stdscr.erase()
    max_y, max_x = stdscr.getmaxyx()

    if max_y < 10 or max_x < 28:
        safe_addstr(stdscr, 0, 0, tr("setup_term_too_small"), attrs["countdown"])
        stdscr.refresh()
        return 1

    bstyle = get_border_style(border_style)
    box_w = min(74, max_x - 2)
    inner_w = box_w - 2
    left = max(1, (max_x - box_w) // 2)

    theme_step_flag = (preview_theme_id is not None) if is_theme_step is None else is_theme_step
    has_preview = (preview_theme_id is not None) or (preview_border_label is not None)
    preview_h = 6 if (has_preview and max_y >= 22) else 0
    sub_h = 1 if subtitle else 0
    header_h = 4 if show_borders else 2  # шапка + заголовок шага
    footer_h = (2 if show_borders else 1) if show_hints else 0
    menu_chrome_h = 2
    spacers_h = 2

    fixed_h = header_h + sub_h + menu_chrome_h + preview_h + footer_h + spacers_h
    avail_items = max(1, max_y - fixed_h)
    visible_items = min(len(items), avail_items)
    if not items and searchable:
        visible_items = 1  # строка-заглушка «Ничего не найдено»

    if selected_idx < scroll_offset:
        scroll_offset = selected_idx
    elif selected_idx >= scroll_offset + visible_items:
        scroll_offset = max(0, selected_idx - visible_items + 1)
    max_scroll = max(0, len(items) - visible_items)
    scroll_offset = max(0, min(scroll_offset, max_scroll))

    total_h = fixed_h + visible_items
    y = max(0, (max_y - total_h) // 2)

    # ─── 1. Шапка мастера ─────────────────────────────
    banner_left = " [ botyaradm Setup Wizard ]"
    banner_right = f"[{step_label}] "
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

    # ─── 2. Вопрос / подзаголовок ──────────────────────
    heading_ptr = format_heading_pointer(pointer_style)
    safe_addstr(stdscr, y, left, heading_ptr, attrs["accent"])
    safe_addstr(
        stdscr,
        y,
        left + len(heading_ptr),
        truncate(title, box_w - len(heading_ptr)),
        attrs["greeting"],
    )
    y += 1

    if subtitle:
        safe_addstr(
            stdscr,
            y,
            left,
            truncate(f"   {subtitle}", box_w),
            attrs["dim"],
        )
        y += 1

    # Строка поиска (занимает место обычного отступа перед списком).
    if searchable:
        if search_mode:
            search_line = tr("found_count", query=search_query, count=len(items))
            safe_addstr(stdscr, y, left, truncate(search_line, box_w), attrs["accent"])
        else:
            safe_addstr(
                stdscr,
                y,
                left,
                truncate(tr("wiz_search_prompt"), box_w),
                attrs["dim"],
            )
    y += 1

    # ─── 3. Список вариантов ───────────────────────────
    top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
    list_title_text = (
        tr("wiz_theme_title", cur=selected_idx + 1, total=len(items))
        if theme_step_flag
        else tr("wiz_options_title")
    )
    if show_borders:
        safe_addstr(
            stdscr,
            y,
            left,
            format_box_top(box_w, bstyle, title=list_title_text, right_badge=top_scroll),
            attrs["border"],
        )
    else:
        list_title = f"  {list_title_text}"
        gap_top = max(1, box_w - len(list_title) - len(top_scroll))
        safe_addstr(
            stdscr,
            y,
            left,
            (list_title + (" " * gap_top) + top_scroll)[:box_w],
            attrs["dim"],
        )
    y += 1

    end_idx = min(len(items), scroll_offset + visible_items)
    if not items and searchable:
        empty_msg = tr("empty_search")
        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        safe_addstr(stdscr, y, left + 1, truncate(empty_msg, inner_w).ljust(inner_w), attrs["dim"])
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1
    for i in range(scroll_offset, end_idx):
        label, desc = items[i]
        is_sel = i == selected_idx
        pointer = format_pointer(pointer_style, is_sel)
        key_tag = f"[{i + 1}] " if (not theme_step_flag and i < 9) else (
            "[0] " if (not theme_step_flag and i == 9) else ""
        )

        right_desc = truncate(desc, max(10, inner_w // 2 - 2)) if desc else ""
        avail_label = max(
            8,
            inner_w - len(pointer) - len(key_tag) - (len(right_desc) + 2 if right_desc else 1),
        )
        left_part = f"{pointer}{key_tag}{truncate(label, avail_label)}"
        gap = max(1, inner_w - len(left_part) - len(right_desc) - 1)

        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        if is_sel:
            row = (left_part + (" " * gap) + right_desc + " ")[:inner_w]
            if len(row) < inner_w:
                row += " " * (inner_w - len(row))
            safe_addstr(stdscr, y, left + 1, row, attrs["selected"])
        else:
            safe_addstr(stdscr, y, left + 1, left_part, attrs["unselected"])
            safe_addstr(
                stdscr,
                y,
                left + 1 + len(left_part),
                " " * gap,
                attrs["unselected"],
            )
            if right_desc:
                safe_addstr(
                    stdscr,
                    y,
                    left + 1 + len(left_part) + gap,
                    right_desc,
                    attrs["dim"],
                )
            safe_addstr(stdscr, y, left + box_w - 2, " ", attrs["unselected"])
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1

    hidden_below = len(items) - end_idx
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

    # ─── 4. Живой предпросмотр темы / рамок ────────────
    if preview_h > 0 and (preview_theme_id is not None or preview_border_label is not None):
        if preview_border_label is not None:
            prev_label = tr("wiz_preview_title", name=preview_border_label)
        else:
            theme = get_theme(preview_theme_id or "botyaradm_classic")
            prev_label = tr("wiz_preview_title", name=theme.name)
        y += 1
        if show_borders:
            safe_addstr(
                stdscr,
                y,
                left,
                format_box_top(box_w, bstyle, title=prev_label),
                attrs["border"],
            )
        else:
            safe_addstr(
                stdscr,
                y,
                left,
                truncate(f"  {prev_label}", box_w),
                attrs["dim"],
            )
        y += 1

        # Строка 1 превью: выбранный пункт
        p_left1 = f"{format_pointer(pointer_style, True)}[1] Hyprland (Wayland)"
        p_right1 = f"{get_last_marker()} [Wayland] "
        p_gap1 = max(1, inner_w - len(p_left1) - len(p_right1))
        row1 = (p_left1 + (" " * p_gap1) + p_right1)[:inner_w]
        if len(row1) < inner_w:
            row1 += " " * (inner_w - len(row1))
        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        safe_addstr(stdscr, y, left + 1, row1, attrs["selected"])
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1

        # Строка 2 превью: обычный пункт + бейдж
        p_left2 = f"{format_pointer(pointer_style, False)}[2] XFCE"
        p_right2 = "[X11] "
        p_gap2 = max(1, inner_w - len(p_left2) - len(p_right2))
        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        safe_addstr(stdscr, y, left + 1, p_left2, attrs["unselected"])
        safe_addstr(
            stdscr,
            y,
            left + 1 + len(p_left2),
            " " * p_gap2,
            attrs["unselected"],
        )
        safe_addstr(
            stdscr,
            y,
            left + 1 + len(p_left2) + p_gap2,
            "[X11]",
            attrs["tag_x11"],
        )
        safe_addstr(stdscr, y, left + box_w - 2, " ", attrs["unselected"])
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1

        # Строка 3 превью: таймер
        p_timer = tr("wiz_preview_timer")
        if show_borders:
            safe_addstr(stdscr, y, left, bstyle.v_left, attrs["border"])
        safe_addstr(
            stdscr,
            y,
            left + 1,
            truncate(p_timer, inner_w).ljust(inner_w),
            attrs["countdown"],
        )
        if show_borders:
            safe_addstr(stdscr, y, left + box_w - 1, bstyle.v_right, attrs["border"])
        y += 1

        if show_borders:
            safe_addstr(stdscr, y, left, format_box_bottom(box_w, bstyle), attrs["border"])
        y += 1
    else:
        y += 1

    # ─── 5. Подвал с подсказками ───────────────────────
    if show_hints:
        if show_borders and y < max_y - 1:
            safe_addstr(stdscr, y, left, format_sep_line(box_w, bstyle), attrs["dim"])
            y += 1
        if y < max_y:
            if search_mode:
                hints = tr("wiz_hints_search")
                if len(hints) > box_w:
                    hints = tr("wiz_hints_search_short")
            else:
                back_hint = tr("wiz_hint_back") if can_go_back else ""
                search_hint = tr("wiz_hint_search") if searchable else ""
                if theme_step_flag:
                    quick_hint = tr("wiz_hint_page")
                    quick_hint_short = "  [PgUp/PgDn]"
                else:
                    quick_hint = tr("wiz_hint_quick_full")
                    quick_hint_short = tr("wiz_hint_quick_short")
                hints = tr("wiz_hints_normal", quick=quick_hint, search=search_hint, back=back_hint)
                if len(hints) > box_w:
                    hints = tr("wiz_hints_med", quick=quick_hint_short, search=search_hint, back=back_hint)
                if len(hints) > box_w:
                    hints = tr("wiz_hints_compact", search=search_hint, back=back_hint)
            safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

    stdscr.refresh()
    return visible_items


def _prompt_step(
    stdscr: "curses.window",
    theme_id: str,
    step_label: str,
    title: str,
    subtitle: str | None,
    items: list[tuple[str, str]],
    initial_idx: int = 0,
    is_theme_step: bool = False,
    can_go_back: bool = False,
    show_borders: bool = True,
    pointer_style: str = ">>",
    show_hints: bool = True,
    preview_theme_ids: list[str] | None = None,
    searchable: bool = False,
    theme_resolver: Callable[[], str] | None = None,
    border_style: str = BORDER_STYLE,
    preview_border_styles: list[str] | None = None,
) -> tuple[str, int]:
    """
    Универсальный экран выбора в мастере.
    Возвращает ("ok", idx), ("back", 0) или ("cancel", 0).
    idx — всегда индекс в ИСХОДном списке items (даже при поиске).

    preview_theme_ids — необязательный список конкретных theme_id для живого
    предпросмотра каждого пункта (по индексу). Используется экраном расписания
    тем, где пункты — это спецификации (в т.ч. случайные), а не сами темы.
    Если None — в режиме темы предпросмотр берётся из THEME_ORDER.

    searchable — включает поиск по списку (клавиша [/]): ввод текста фильтрует
    пункты через botyaramatch (нечётко + исправление раскладки), Enter выбирает,
    Esc отменяет поиск и возвращает полный список.

    theme_resolver — опциональная функция для живого обновления темы по
    расписанию (используется на экранах, где не активен предпросмотр тем).
    """
    full_count = len(items)
    selected_idx = max(0, min(initial_idx, full_count - 1))
    scroll_offset = 0
    query = ""
    search_mode = False

    def _preview_theme_for(idx: int) -> str:
        if preview_theme_ids is not None and 0 <= idx < len(preview_theme_ids):
            return preview_theme_ids[idx]
        return THEME_ORDER[idx]

    def _debounce_preview() -> None:
        nonlocal preview_pending_until
        if is_theme_step:
            preview_pending_until = time.monotonic() + THEME_PREVIEW_DEBOUNCE_SEC
            stdscr.timeout(30)

    idle_timeout_ms = 1000 if (not is_theme_step and theme_resolver is not None) else -1
    active_theme = (
        _preview_theme_for(selected_idx)
        if is_theme_step
        else (theme_resolver() if theme_resolver is not None else theme_id)
    )
    attrs = init_theme_colors(active_theme, stdscr)
    applied_theme = active_theme
    preview_pending_until: float | None = None
    stdscr.timeout(idle_timeout_ms)

    while True:
        # Живое переключение темы по расписанию (на экранах без превью тем).
        if not is_theme_step and theme_resolver is not None:
            scheduled_theme = theme_resolver()
            if scheduled_theme != applied_theme:
                attrs = init_theme_colors(scheduled_theme, stdscr)
                applied_theme = scheduled_theme

        # Видимый список: при поиске — отфильтрованные индексы исходного items.
        if searchable and query:
            view_indices = filter_indices(query, items)
        else:
            view_indices = list(range(full_count))
        view_items = [items[i] for i in view_indices]
        view_count = len(view_items)
        selected_idx = max(0, min(selected_idx, view_count - 1)) if view_count else 0
        cur_orig = view_indices[selected_idx] if view_count else None

        desired_theme = (
            _preview_theme_for(cur_orig)
            if (is_theme_step and cur_orig is not None)
            else None
        )
        if is_theme_step and preview_pending_until is not None:
            if time.monotonic() >= preview_pending_until:
                if desired_theme is not None and desired_theme != applied_theme:
                    attrs = init_theme_colors(desired_theme, stdscr)
                    applied_theme = desired_theme
                preview_pending_until = None
                stdscr.timeout(idle_timeout_ms)

        preview_id = applied_theme if is_theme_step else None
        active_border_style = border_style
        border_preview_label: str | None = None
        if (
            preview_border_styles is not None
            and cur_orig is not None
            and 0 <= cur_orig < len(preview_border_styles)
        ):
            active_border_style = preview_border_styles[cur_orig]
            border_preview_label = get_border_style_name(active_border_style)

        visible_items = _draw_wizard_box(
            stdscr=stdscr,
            attrs=attrs,
            step_label=step_label,
            title=title,
            subtitle=subtitle,
            items=view_items,
            selected_idx=selected_idx,
            scroll_offset=scroll_offset,
            preview_theme_id=preview_id,
            can_go_back=can_go_back,
            show_borders=show_borders,
            pointer_style=pointer_style,
            show_hints=show_hints,
            searchable=searchable,
            search_mode=search_mode,
            search_query=query,
            border_style=active_border_style,
            is_theme_step=is_theme_step,
            preview_border_label=border_preview_label,
        )

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)

        # get_wch() декодирует UTF-8 в полноценные Unicode-символы (важно для
        # поиска на кириллице и исправления раскладки). Специальные клавиши
        # приходят как int, символы — как str; нормализуем символы в ord().
        try:
            raw_key = stdscr.get_wch()
        except curses.error:
            continue
        key = ord(raw_key) if isinstance(raw_key, str) else raw_key

        if key == curses.KEY_RESIZE:
            continue

        if key == 27:
            cur_timeout = 30 if preview_pending_until is not None else idle_timeout_ms
            key = decode_escape_sequence(stdscr, cur_timeout)
            if key == curses.ERR:
                continue

        if key == 3:
            raise KeyboardInterrupt

        # ─── Режим поиска: ввод текста фильтрует список ─
        if search_mode:
            if key == 27:  # Esc — отменить поиск, вернуть полный список
                search_mode = False
                query = ""
                selected_idx = 0
                scroll_offset = 0
                _debounce_preview()
                continue
            if key in (curses.KEY_ENTER, 10, 13):
                if view_count:
                    stdscr.timeout(-1)
                    return ("ok", view_indices[selected_idx])
                continue
            if key in (curses.KEY_BACKSPACE, 127, 8):
                query = query[:-1]
                selected_idx = 0
                scroll_offset = 0
                if not query:
                    search_mode = False
                _debounce_preview()
                continue
            if key == 21:  # Ctrl+U — очистить запрос и выйти из поиска
                query = ""
                search_mode = False
                selected_idx = 0
                scroll_offset = 0
                _debounce_preview()
                continue
            if key in (curses.KEY_UP, curses.KEY_DOWN) and view_count:
                if key == curses.KEY_UP:
                    selected_idx = (selected_idx - 1) % view_count
                else:
                    selected_idx = (selected_idx + 1) % view_count
                _debounce_preview()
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
                    _debounce_preview()
                continue
            continue

        # ─── Обычный режим ─────────────────────────────
        if searchable and key == ord("/"):
            search_mode = True
            query = ""
            selected_idx = 0
            scroll_offset = 0
            continue

        if key in (ord("q"), ord("Q"), 27):
            stdscr.timeout(-1)
            return ("cancel", 0)

        if can_go_back and key in (
            curses.KEY_BACKSPACE,
            127,
            8,
            ord("b"),
            ord("B"),
        ):
            stdscr.timeout(-1)
            return ("back", 0)

        if key in (curses.KEY_ENTER, 10, 13):
            if view_count:
                stdscr.timeout(-1)
                return ("ok", view_indices[selected_idx])
            continue

        if not is_theme_step:
            if ord("1") <= key <= ord("9"):
                idx = key - ord("1")
                if idx < full_count:
                    return ("ok", idx)
            elif key == ord("0") and full_count >= 10:
                return ("ok", 9)

        prev_idx = selected_idx
        if view_count:
            if key in (curses.KEY_UP, ord("k"), ord("K")):
                selected_idx = (selected_idx - 1) % view_count
            elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
                selected_idx = (selected_idx + 1) % view_count
            elif key in (curses.KEY_HOME, ord("g")):
                selected_idx = 0
            elif key in (curses.KEY_END, ord("G")):
                selected_idx = view_count - 1
            elif key == curses.KEY_PPAGE:
                selected_idx = max(0, selected_idx - visible_items)
            elif key == curses.KEY_NPAGE:
                selected_idx = min(view_count - 1, selected_idx + visible_items)

        if is_theme_step and selected_idx != prev_idx:
            _debounce_preview()

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)


def _wizard_main(
    stdscr: "curses.window",
    users: list[str],
    initial_settings: dict[str, Any],
) -> dict[str, Any] | None:
    """Логика переходов между шагами мастера настройки."""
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

    multi_user = len(users) > 1
    result = dict(initial_settings)

    if not multi_user:
        result["ask_user_always"] = False
        result["default_user"] = users[0]

    # Список этапов зависит от числа пользователей:
    # >1 пользователь: ["language", "ask_user_mode", ("default_user"), "password", "theme"]
    #  1 пользователь: ["language", "password", "theme"]
    stage = "language"
    total_main_steps = 4 if multi_user else 3
    lang_codes = [opt[0] for opt in LANGUAGE_OPTIONS]

    while True:
        current_theme = effective_theme_id(result)
        cur_borders = bool(result.get("show_borders", SHOW_BORDERS))
        cur_border_style = str(result.get("border_style", BORDER_STYLE))
        cur_pointer = str(result.get("pointer_style", POINTER_STYLE))
        cur_hints = bool(result.get("show_hints", SHOW_HINTS))
        resolve_live_theme = lambda: effective_theme_id(result)

        if stage == "language":
            cur_lang = str(result.get("language", DEFAULT_LANGUAGE))
            init_idx = lang_codes.index(cur_lang) if cur_lang in lang_codes else 0
            action, idx = _prompt_step(
                stdscr=stdscr,
                theme_id=current_theme,
                step_label=tr("wiz_step_label", num=1, total=total_main_steps),
                title=tr("wiz_lang_title"),
                subtitle=tr("wiz_lang_subtitle"),
                items=[(name, desc) for _code, name, desc in LANGUAGE_OPTIONS],
                initial_idx=init_idx,
                can_go_back=False,
                show_borders=cur_borders,
                pointer_style=cur_pointer,
                show_hints=cur_hints,
                theme_resolver=resolve_live_theme,
                border_style=cur_border_style,
            )
            if action == "cancel":
                return None
            chosen_lang = lang_codes[idx]
            result["language"] = chosen_lang
            set_language(chosen_lang)
            stage = "ask_user_mode" if multi_user else "password"

        elif stage == "ask_user_mode":
            init_idx = 0 if result.get("ask_user_always", False) else 1
            action, idx = _prompt_step(
                stdscr=stdscr,
                theme_id=current_theme,
                step_label=tr("wiz_step_label", num=2, total=total_main_steps),
                title=tr("wiz_ask_user_title"),
                subtitle=tr("wiz_ask_user_sub", count=len(users), users=", ".join(users[:4])),
                items=[
                    (tr("wiz_ask_user_yes"), tr("wiz_ask_user_yes_desc")),
                    (tr("wiz_ask_user_no"), tr("wiz_ask_user_no_desc")),
                ],
                initial_idx=init_idx,
                can_go_back=True,
                show_borders=cur_borders,
                pointer_style=cur_pointer,
                show_hints=cur_hints,
                theme_resolver=resolve_live_theme,
                border_style=cur_border_style,
            )
            if action == "cancel":
                return None
            if action == "back":
                stage = "language"
                continue
            if idx == 0:
                result["ask_user_always"] = True
                if result.get("default_user") not in users:
                    result["default_user"] = users[0]
                stage = "password"
            else:
                result["ask_user_always"] = False
                stage = "default_user"

        elif stage == "default_user":
            cur_def = result.get("default_user", users[0])
            init_idx = users.index(cur_def) if cur_def in users else 0
            action, idx = _prompt_step(
                stdscr=stdscr,
                theme_id=current_theme,
                step_label=tr("wiz_step_label", num=2, total=total_main_steps),
                title=tr("wiz_def_user_title"),
                subtitle=tr("wiz_def_user_sub"),
                items=[(u, tr("system_user")) for u in users],
                initial_idx=init_idx,
                can_go_back=True,
                show_borders=cur_borders,
                pointer_style=cur_pointer,
                show_hints=cur_hints,
                theme_resolver=resolve_live_theme,
                border_style=cur_border_style,
            )
            if action == "cancel":
                return None
            if action == "back":
                stage = "ask_user_mode"
                continue
            result["default_user"] = users[idx]
            stage = "password"

        elif stage == "password":
            step_num = 3 if multi_user else 2
            sub = (
                tr("wiz_pwd_sub_single", user=users[0])
                if not multi_user
                else tr("wiz_pwd_sub_multi")
            )
            init_idx = 1 if result.get("require_password", False) else 0
            action, idx = _prompt_step(
                stdscr=stdscr,
                theme_id=current_theme,
                step_label=tr("wiz_step_label", num=step_num, total=total_main_steps),
                title=tr("wiz_pwd_title"),
                subtitle=sub,
                items=[
                    (tr("wiz_pwd_no"), tr("wiz_pwd_no_desc")),
                    (tr("wiz_pwd_yes"), tr("wiz_pwd_yes_desc")),
                ],
                initial_idx=init_idx,
                can_go_back=True,
                show_borders=cur_borders,
                pointer_style=cur_pointer,
                show_hints=cur_hints,
                theme_resolver=resolve_live_theme,
                border_style=cur_border_style,
            )
            if action == "cancel":
                return None
            if action == "back":
                if multi_user:
                    stage = "ask_user_mode" if result.get("ask_user_always") else "default_user"
                else:
                    stage = "language"
                continue
            result["require_password"] = idx == 1
            stage = "theme"

        elif stage == "theme":
            step_num = 4 if multi_user else 3
            hidden_themes = result.get("hidden_themes", [])
            # Случайные режимы + все видимые конкретные темы (как в меню настроек).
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
            cur_tid = str(result.get("theme", "botyaradm_classic"))
            init_idx = specs.index(cur_tid) if cur_tid in specs else 0
            visible_count = len(get_visible_theme_ids(hidden_themes))
            theme_word = plural(visible_count, "тема", "темы", "тем", "theme", "themes")
            theme_sub = (
                tr("theme_sub_no_rand", count=visible_count, word=theme_word)
                if are_random_themes_hidden(hidden_themes)
                else tr("theme_sub_with_rand", count=visible_count, word=theme_word)
            )

            action, idx = _prompt_step(
                stdscr=stdscr,
                theme_id=current_theme,
                step_label=tr("wiz_step_label", num=step_num, total=total_main_steps),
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
            if action == "cancel":
                return None
            if action == "back":
                stage = "password"
                continue

            result["theme"] = specs[idx]
            result["setup_completed"] = True
            return result


def run_setup_wizard(
    users: list[str],
    current_settings: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Запускает интерактивный мастер первоначальной настройки.
    При успешном завершении сохраняет настройки в settings.json и возвращает их.
    Возвращает None если пользователь отменил настройку.
    """
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    base = default_settings()
    if current_settings:
        base.update(current_settings)

    prev_lang = get_language()
    set_language(base.get("language"))

    if not users:
        users = [str(base.get("default_user", "user"))]

    def _wrapped(stdscr: "curses.window") -> dict[str, Any] | None:
        try:
            return _wizard_main(stdscr, users, base)
        finally:
            try:
                stdscr.erase()
                stdscr.refresh()
            except curses.error:
                pass

    try:
        configured = curses.wrapper(_wrapped)
    finally:
        reset_tty_palette()
    if configured is None:
        set_language(prev_lang)
        return None

    set_language(configured.get("language"))
    save_settings(configured)
    return configured
