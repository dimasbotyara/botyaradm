"""
settings_menu.py — Полноценное меню настроек botyaradm (клавиша `w`).

В отличие от мастера первоначальной настройки (setup_wizard, флаг --setup),
меню настроек:
  - открывается поверх главного меню в любой момент;
  - показывает все текущие значения одним списком (без вопросов-шагов);
  - применяет и сохраняет изменения сразу при переключении;
  - [Esc/q] возвращает в главное меню.

Новые настройки временно не добавляются — только существующие:
  тема оформления, опрос пользователя, пользователь по умолчанию, пароль.
"""

import curses
import locale
from typing import Any

from settings import save_settings
from setup_wizard import _prompt_step
from themes import (
    THEME_ORDER,
    THEMES,
    init_theme_colors,
    reset_tty_palette,
)
from tui_utils import decode_escape_sequence, safe_addstr, truncate


def _draw_settings_box(
    stdscr: "curses.window",
    attrs: dict[str, int],
    rows: list[dict[str, Any]],
    selected_idx: int,
    scroll_offset: int,
) -> int:
    """Отрисовывает экран меню настроек. Возвращает число видимых строк."""
    stdscr.erase()
    max_y, max_x = stdscr.getmaxyx()

    if max_y < 10 or max_x < 28:
        safe_addstr(stdscr, 0, 0, "botyaradm: терминал слишком мал", attrs["countdown"])
        stdscr.refresh()
        return 1

    box_w = min(74, max_x - 2)
    inner_w = box_w - 2
    left = max(1, (max_x - box_w) // 2)

    header_h = 4       # шапка + заголовок
    menu_chrome_h = 2  # рамка списка
    footer_h = 2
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
    top_border = "+" + "=" * inner_w + "+"
    safe_addstr(stdscr, y, left, top_border, attrs["border"])
    y += 1

    banner_left = " [ botyaradm // Настройки ]"
    banner_right = "[w] "
    gap_banner = max(1, inner_w - len(banner_left) - len(banner_right))
    banner_mid = (banner_left + (" " * gap_banner) + banner_right)[:inner_w]
    safe_addstr(stdscr, y, left, "|", attrs["border"])
    safe_addstr(stdscr, y, left + 1, banner_mid, attrs["accent"])
    safe_addstr(stdscr, y, left + box_w - 1, "|", attrs["border"])
    y += 1

    safe_addstr(stdscr, y, left, top_border, attrs["border"])
    y += 1

    # ─── 2. Заголовок и подзаголовок ───────────────────
    safe_addstr(stdscr, y, left, " > ", attrs["accent"])
    safe_addstr(
        stdscr,
        y,
        left + 3,
        truncate("Настройки botyaradm", box_w - 3),
        attrs["greeting"],
    )
    y += 1
    safe_addstr(
        stdscr,
        y,
        left,
        truncate("   Изменения сохраняются сразу · Esc — вернуться в меню", box_w),
        attrs["dim"],
    )
    y += 2

    # ─── 3. Список настроек ────────────────────────────
    top_scroll = f" ^ +{scroll_offset} " if scroll_offset > 0 else ""
    list_title = "+-[ Настройки ]"
    fill_top = max(0, box_w - len(list_title) - len(top_scroll) - 1)
    safe_addstr(
        stdscr,
        y,
        left,
        (list_title + ("-" * fill_top) + top_scroll + "+")[:box_w],
        attrs["border"],
    )
    y += 1

    end_idx = min(len(rows), scroll_offset + visible_items)
    for i in range(scroll_offset, end_idx):
        row = rows[i]
        label: str = row["label"]
        value: str = row["value"]
        enabled: bool = row["enabled"]
        is_sel = i == selected_idx

        pointer = " >> " if is_sel else "    "
        shortcut = str(i + 1) if i < 9 else ("0" if i == 9 else " ")
        key_tag = f"[{shortcut}] " if shortcut != " " else "    "

        right_value = truncate(value, max(10, inner_w // 2 - 2))
        avail_label = max(
            8,
            inner_w - len(pointer) - len(key_tag) - (len(right_value) + 2 if right_value else 1),
        )
        left_part = f"{pointer}{key_tag}{truncate(label, avail_label)}"
        gap = max(1, inner_w - len(left_part) - len(right_value) - 1)

        safe_addstr(stdscr, y, left, "|", attrs["border"])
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
        safe_addstr(stdscr, y, left + box_w - 1, "|", attrs["border"])
        y += 1

    hidden_below = len(rows) - end_idx
    bot_scroll = f" v +{hidden_below} " if hidden_below > 0 else ""
    fill_b = max(0, inner_w - len(bot_scroll))
    safe_addstr(
        stdscr,
        y,
        left,
        ("+" + ("-" * fill_b) + bot_scroll + "+")[:box_w],
        attrs["border"],
    )
    y += 1

    # ─── 4. Подвал с подсказками ───────────────────────
    if y < max_y - 1:
        safe_addstr(stdscr, y, left, "-" * box_w, attrs["dim"])
        y += 1
    if y < max_y:
        hints = " [Up/Down,j/k] Выбор  [Enter] Изменить  [←/→] Перекл.  [Esc] Назад"
        if box_w < 58:
            hints = " [Up/Down] Выбор  [Enter] Изменить  [Esc] Назад"
        safe_addstr(stdscr, y, left, truncate(hints, box_w), attrs["dim"])

    stdscr.refresh()
    return visible_items


def _bool_label(value: bool) -> str:
    return "Да" if value else "Нет"


def _settings_main(
    stdscr: "curses.window",
    users: list[str],
    result: dict[str, Any],
) -> dict[str, Any]:
    """Цикл интерактивного меню настроек. Возвращает (уже сохранённый) result."""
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
    stdscr.timeout(-1)

    multi_user = len(users) > 1

    def build_rows() -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        theme_id = str(result.get("theme", "botyaradm_classic"))
        rows.append(
            {
                "key": "theme",
                "label": "Тема оформления",
                "value": THEMES[theme_id].name if theme_id in THEMES else theme_id,
                "enabled": True,
            }
        )
        if multi_user:
            rows.append(
                {
                    "key": "ask_user_always",
                    "label": "Всегда спрашивать пользователя",
                    "value": _bool_label(bool(result.get("ask_user_always", False))),
                    "enabled": True,
                }
            )
            ask_always = bool(result.get("ask_user_always", False))
            rows.append(
                {
                    "key": "default_user",
                    "label": "Пользователь по умолчанию",
                    "value": "—" if ask_always else str(result.get("default_user", users[0])),
                    "enabled": not ask_always,
                }
            )
        rows.append(
            {
                "key": "require_password",
                "label": "Запрашивать пароль при входе",
                "value": _bool_label(bool(result.get("require_password", False))),
                "enabled": True,
            }
        )
        return rows

    rows = build_rows()
    selected_idx = 0
    scroll_offset = 0
    attrs = init_theme_colors(str(result.get("theme", "botyaradm_classic")), stdscr)

    def apply_and_save() -> None:
        save_settings(result)

    while True:
        rows = build_rows()
        selected_idx = max(0, min(selected_idx, len(rows) - 1))

        visible_items = _draw_settings_box(
            stdscr=stdscr,
            attrs=attrs,
            rows=rows,
            selected_idx=selected_idx,
            scroll_offset=scroll_offset,
        )

        if selected_idx < scroll_offset:
            scroll_offset = selected_idx
        elif selected_idx >= scroll_offset + visible_items:
            scroll_offset = max(0, selected_idx - visible_items + 1)

        key = stdscr.getch()
        if key == curses.KEY_RESIZE:
            continue

        if key == 27:
            key = decode_escape_sequence(stdscr, -1)
            if key == curses.ERR:
                continue

        if key == 3:
            raise KeyboardInterrupt

        if key in (ord("q"), ord("Q"), 27):
            return result

        current = rows[selected_idx]
        is_bool = current["key"] in ("ask_user_always", "require_password")

        def toggle_current() -> None:
            if current["key"] == "ask_user_always":
                result["ask_user_always"] = not bool(result.get("ask_user_always", False))
                if result["ask_user_always"] and result.get("default_user") not in users:
                    result["default_user"] = users[0]
            elif current["key"] == "require_password":
                result["require_password"] = not bool(result.get("require_password", False))
            apply_and_save()

        def activate_current() -> None:
            nonlocal attrs
            if not current["enabled"]:
                return
            if is_bool:
                toggle_current()
                return
            if current["key"] == "theme":
                prev_theme = str(result.get("theme", "botyaradm_classic"))
                theme_items = [
                    (THEMES[tid].name, THEMES[tid].description) for tid in THEME_ORDER
                ]
                init_idx = (
                    THEME_ORDER.index(prev_theme) if prev_theme in THEME_ORDER else 0
                )
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=prev_theme,
                    step_label="Тема",
                    title="Выбери тему оформления:",
                    subtitle="Листай стрелками — цвета меняются в реальном времени!",
                    items=theme_items,
                    initial_idx=init_idx,
                    is_theme_step=True,
                    can_go_back=True,
                )
                if action == "ok":
                    result["theme"] = THEME_ORDER[idx]
                    attrs = init_theme_colors(result["theme"], stdscr)
                    apply_and_save()
                else:
                    # Отмена — возвращаем прежнюю палитру
                    attrs = init_theme_colors(prev_theme, stdscr)
                return
            if current["key"] == "default_user":
                cur_def = str(result.get("default_user", users[0]))
                init_idx = users.index(cur_def) if cur_def in users else 0
                action, idx = _prompt_step(
                    stdscr=stdscr,
                    theme_id=str(result.get("theme", "botyaradm_classic")),
                    step_label="Пользователь",
                    title="Пользователь по умолчанию:",
                    subtitle="Этот пользователь будет входить автоматически",
                    items=[(u, "Системный пользователь") for u in users],
                    initial_idx=init_idx,
                    can_go_back=True,
                )
                if action == "ok":
                    result["default_user"] = users[idx]
                    apply_and_save()

        if key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            activate_current()
            continue

        if key in (curses.KEY_LEFT, curses.KEY_RIGHT) and is_bool and current["enabled"]:
            toggle_current()
            continue

        if ord("1") <= key <= ord("9"):
            idx = key - ord("1")
            if idx < len(rows):
                selected_idx = idx
                activate_current()
            continue
        if key == ord("0") and len(rows) >= 10:
            selected_idx = 9
            activate_current()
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


def run_settings_menu(
    users: list[str],
    current_settings: dict[str, Any] | None = None,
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

    result = dict(current_settings) if current_settings else {}
    if not users:
        users = [str(result.get("default_user", "user"))]

    def _wrapped(stdscr: "curses.window") -> dict[str, Any]:
        try:
            return _settings_main(stdscr, users, result)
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
