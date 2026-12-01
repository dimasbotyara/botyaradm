"""
minimal_ui.py — Минималистичный цветной ANSI-интерфейс в стиле вывода терминала.

Используется для:
  - `botyaradm -m` / `--minimal`: реальный выбор и запуск DE/WM с цветами активной
    темы, без curses и очистки экрана.
  - `botyaradm -m -s` / `--minimal --settings`: минималистичное меню настроек
    с реальным выбором всех параметров прямо в терминале.
"""

from __future__ import annotations

import getpass
import os
import sys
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
    SETTINGS_FILE,
    SHOW_BORDERS,
    SHOW_GREETING,
    SHOW_HINTS,
    SHOW_LAST_MARKER,
    SHOW_SECONDS,
    SHOW_SESSION_TYPE,
    SHOW_STATUS_BAR,
    TIME_FORMAT,
    TTY_OPTION_EXEC,
)
from detector import detect_sessions, get_session_desktop_env, get_session_type
from fuzzy_search import filter_indices
from greetings import get_greeting
from history import get_last_used, get_last_user, sort_sessions, sort_users
from i18n import (
    LANGUAGE_NAMES,
    LANGUAGE_OPTIONS,
    get_last_marker,
    get_pointer_styles,
    get_tty_option_name,
    plural,
    set_language,
    tr,
)
from launcher import execute_power_action, launch, launch_greetd
from settings import default_settings, save_settings
from themes import (
    APP_THEME_SPEC,
    THEME_ORDER,
    THEMES,
    are_random_themes_hidden,
    build_hidden_theme_options,
    build_theme_picker_options,
    effective_theme_id,
    format_hidden_themes_summary,
    get_theme,
    get_theme_schedule_presets,
    get_visible_theme_ids,
    is_light_theme,
    is_rule_covered_by_others,
    resolve_hidden_theme_ids,
    resolve_schedule_for_hour,
    resolve_theme_spec,
    theme_display_name,
    theme_spec_name,
)
from tui_utils import (
    BORDER_STYLE_IDS,
    format_box_bottom,
    format_box_top,
    format_clock,
    format_hour_label,
    get_border_style,
    get_border_style_name,
    get_border_styles,
)
from updater import is_git_repo, run_git_update

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"

# Маппинг curses.COLOR_* (0..7) в базовые ANSI коды текста (30..37)
_CURSES_TO_ANSI_FG = {
    0: 30,  # black
    1: 31,  # red
    2: 32,  # green
    3: 33,  # yellow
    4: 34,  # blue
    5: 35,  # magenta
    6: 36,  # cyan
    7: 37,  # white
}


def should_use_color(color_mode: str = "auto") -> bool:
    """Определяет, нужно ли использовать ANSI-цвета."""
    mode = (color_mode or "auto").lower()
    if mode == "never":
        return False
    if mode == "always":
        return True
    if os.environ.get("NO_COLOR"):
        return False
    term = os.environ.get("TERM", "")
    if term == "dumb":
        return False
    try:
        return sys.stdout.isatty()
    except (AttributeError, OSError, ValueError):
        return False


def _supports_256_color() -> bool:
    """Проверяет поддержку 256-цветной ANSI палитры в терминале."""
    colorterm = os.environ.get("COLORTERM", "").lower()
    if colorterm in ("truecolor", "24bit"):
        return True
    term = os.environ.get("TERM", "").lower()
    if "256color" in term or "kitty" in term or "alacritty" in term or "foot" in term or "wezterm" in term:
        return True
    return False


class AnsiPalette:
    """Лёгкая обёртка ANSI-цветов поверх темы botyaradm."""

    def __init__(self, theme_id: str | None = None, enabled: bool = True) -> None:
        self.enabled = enabled
        self.use_256 = enabled and _supports_256_color()
        self.theme = get_theme(theme_id)

    def _code(self, role: str, bold: bool = False) -> str:
        if not self.enabled:
            return ""
        if role == "bold":
            return _BOLD
        if role == "dim_plain":
            return _DIM

        if self.use_256:
            pal = self.theme.palette_256
            if role == "selected":
                fg = pal.get("selected_fg", 255)
                bg = pal.get("selected_bg", 27)
                return f"\033[1;38;5;{fg};48;5;{bg}m"
            idx = pal.get(role, pal.get("accent", 51))
            prefix = "1;" if bold or role in ("accent", "greeting", "last", "error", "success", "countdown") else ""
            return f"\033[{prefix}38;5;{idx}m"

        pal8 = self.theme.palette_8
        if role == "selected":
            fg = _CURSES_TO_ANSI_FG.get(pal8.get("selected_fg", 7), 37)
            bg = _CURSES_TO_ANSI_FG.get(pal8.get("selected_bg", 4), 34) + 10
            return f"\033[1;{fg};{bg}m"
        cval = pal8.get(role, pal8.get("accent", 6))
        ansi_fg = _CURSES_TO_ANSI_FG.get(cval, 37)
        if role == "dim":
            return f"\033[2;{ansi_fg}m"
        is_bold = bold or role in ("accent", "greeting", "last", "error", "success", "countdown")
        return f"\033[{'1;' if is_bold else ''}{ansi_fg}m"

    def paint(self, role: str, text: str, bold: bool = False) -> str:
        if not self.enabled or not text:
            return text
        code = self._code(role, bold=bold)
        return f"{code}{text}{_RESET}" if code else text

    def swatch(self, theme_id: str) -> str:
        """Возвращает компактный цветовой индикатор темы для списков."""
        if not self.enabled:
            return ""
        t = get_theme(theme_id)
        if self.use_256:
            p = t.palette_256
            cols = [p["accent"], p["unselected"], p["selected_bg"], p["tag_x11"], p["tag_wayland"]]
            blocks = "".join(f"\033[38;5;{c}m██" for c in cols)
            return f"{blocks}{_RESET}"
        p8 = t.palette_8
        cols8 = [p8["accent"], p8["unselected"], p8["selected_bg"], p8["tag_x11"]]
        blocks = "".join(f"\033[{_CURSES_TO_ANSI_FG.get(c, 37)}m██" for c in cols8)
        return f"{blocks}{_RESET}"

    def session_badge(self, exec_cmd: str) -> str:
        stype = get_session_type(exec_cmd)
        if stype == "wayland":
            return self.paint("tag_wayland", "[Wayland]")
        if stype == "tty":
            return self.paint("tag_tty", "[TTY]")
        return self.paint("tag_x11", "[X11]")


def _is_ru() -> bool:
    from i18n import get_language
    return get_language() == "ru"


def _msg(ru_text: str, en_text: str) -> str:
    return ru_text if _is_ru() else en_text


def _safe_input(prompt: str) -> str | None:
    """Читает строку из stdin; при EOF/Ctrl+C возвращает None."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def _confirm_yn(pal: AnsiPalette, prompt_text: str, default_yes: bool = False) -> bool:
    hint = "[Y/n]" if default_yes else "[y/N]"
    raw = _safe_input(pal.paint("countdown", f"{prompt_text} {hint}: "))
    if raw is None:
        return False
    ans = raw.strip().lower()
    if not ans:
        return default_yes
    return ans in ("y", "yes", "д", "да", "1", "true")


def _filter_sessions(
    raw_sessions: list[tuple[str, str]],
    settings_dict: dict[str, Any],
) -> list[tuple[str, str]]:
    hidden = set(settings_dict.get("hidden_sessions", []))
    if not hidden:
        return raw_sessions
    filtered = [(name, cmd) for name, cmd in raw_sessions if cmd not in hidden]
    if filtered:
        return filtered
    tty_only = [s for s in raw_sessions if s[1] == TTY_OPTION_EXEC]
    return tty_only if tty_only else raw_sessions


def _session_label(name: str, cmd: str) -> str:
    return get_tty_option_name() if cmd == TTY_OPTION_EXEC else name


def _print_banner(
    pal: AnsiPalette,
    title: str,
    show_borders: bool = True,
    border_style: str = BORDER_STYLE,
) -> None:
    if show_borders:
        bstyle = get_border_style(border_style)
        box_w = max(len(title) + 6, 48)
        inner_w = box_w - 2
        mid = f" {title}".ljust(inner_w)[:inner_w]
        print(pal.paint("border", format_box_top(box_w, bstyle, is_header=True)))
        print(
            pal.paint("border", bstyle.hdr_v_left)
            + pal.paint("accent", mid, bold=True)
            + pal.paint("border", bstyle.hdr_v_right)
        )
        print(pal.paint("border", format_box_bottom(box_w, bstyle, is_header=True)))
    else:
        print(pal.paint("accent", f"=== {title} ===", bold=True))


# ─── Минималистичное меню настроек (-m -s / [s]) ──────────────────────────────


def _pick_from_numbered_list(
    pal: AnsiPalette,
    title: str,
    items: list[tuple[str, str]],
    current_idx: int = -1,
    searchable: bool = False,
    swatch_ids: list[str] | None = None,
) -> int | None:
    """Показывает нумерованный список вариантов с поддержкой /поиска."""
    query = ""
    while True:
        if query:
            indices = filter_indices(query, items)
        else:
            indices = list(range(len(items)))

        print()
        print(pal.paint("accent", f"  {title}", bold=True))
        if query:
            print(pal.paint("dim", f"  /{query} ({len(indices)}/{len(items)})"))

        if not indices:
            print(pal.paint("error", f"  {_msg('Ничего не найдено.', 'Nothing found.')}"))
        else:
            for pos, orig_idx in enumerate(indices, start=1):
                name, desc = items[orig_idx]
                is_cur = orig_idx == current_idx
                num_str = pal.paint("accent", f"[{pos:2d}]")
                mark = pal.paint("success", "* ") if is_cur else "  "
                swatch = f"{pal.swatch(swatch_ids[orig_idx])} " if swatch_ids else ""
                name_str = pal.paint("selected" if is_cur else "unselected", name)
                desc_str = pal.paint("dim", f" — {desc}") if desc else ""
                print(f"  {mark}{num_str} {swatch}{name_str}{desc_str}")

        hint_parts = [f"1-{len(indices)}"] if indices else []
        if searchable:
            hint_parts.append(_msg("/поиск", "/search"))
            if query:
                hint_parts.append(_msg("c=сброс", "c=clear"))
        hint_parts.append(_msg("0/q=назад", "0/q=back"))
        raw = _safe_input(pal.paint("dim", f"  {_msg('Выбор', 'Choice')} ({', '.join(hint_parts)}): "))
        if raw is None:
            return None
        val = raw.strip()
        if not val or val in ("0", "q", "Q", "back", "назад"):
            if query and val == "":
                query = ""
                continue
            return None
        if searchable and val.startswith("/"):
            query = val[1:].strip()
            continue
        if searchable and query and val.lower() in ("c", "clear"):
            query = ""
            continue
        if val.isdigit():
            picked_pos = int(val)
            if 1 <= picked_pos <= len(indices):
                return indices[picked_pos - 1]
        # Попробуем текстовый поиск если ввели не число
        if searchable and indices:
            matched = filter_indices(val, [(items[i][0], items[i][1]) for i in indices])
            if len(matched) == 1:
                return indices[matched[0]]
            query = val
            continue
        print(pal.paint("error", f"  {_msg('Неверный выбор.', 'Invalid choice.')}"))


def _edit_hidden_sessions_minimal(
    pal: AnsiPalette,
    result: dict[str, Any],
    sessions_list: list[tuple[str, str]],
) -> None:
    while True:
        hidden = set(result.get("hidden_sessions", []))
        print()
        print(pal.paint("accent", f"  {_msg('Скрытие DE/WM ([x] скрыто, [ ] показано)', 'Hide DE/WM ([x] hidden, [ ] shown)')}", bold=True))
        for idx, (name, cmd) in enumerate(sessions_list, start=1):
            is_hidden = cmd in hidden
            box = pal.paint("error", "[x]") if is_hidden else pal.paint("success", "[ ]")
            label = _session_label(name, cmd)
            badge = pal.session_badge(cmd)
            print(f"  {pal.paint('accent', f'[{idx:2d}]')} {box} {pal.paint('dim' if is_hidden else 'unselected', label)} {badge}")

        raw = _safe_input(pal.paint("dim", f"  {_msg('Номер для переключения (0/Enter = назад)', 'Number to toggle (0/Enter = back)')}: "))
        if raw is None:
            return
        val = raw.strip()
        if not val or val in ("0", "q", "Q"):
            return
        if val.isdigit():
            pos = int(val)
            if 1 <= pos <= len(sessions_list):
                cmd = sessions_list[pos - 1][1]
                if cmd in hidden:
                    hidden.remove(cmd)
                else:
                    if len(sessions_list) - len(hidden) <= 1:
                        print(pal.paint("error", f"  {tr('hs_warn_last')}"))
                        continue
                    hidden.add(cmd)
                result["hidden_sessions"] = sorted(hidden)
                save_settings(result)
                continue
        print(pal.paint("error", f"  {_msg('Неверный номер.', 'Invalid number.')}"))


def _edit_hidden_themes_minimal(pal: AnsiPalette, result: dict[str, Any]) -> None:
    query = ""
    while True:
        hidden_rules: list[str] = list(result.get("hidden_themes", []))
        options = build_hidden_theme_options()
        if query:
            view_indices = filter_indices(query, [(o[1], o[2]) for o in options])
        else:
            view_indices = list(range(len(options)))

        visible_cnt = len(get_visible_theme_ids(hidden_rules))
        print()
        print(pal.paint("accent", f"  {_msg('Скрытие тем', 'Hide themes')} ({visible_cnt}/{len(THEME_ORDER)} {_msg('видимо', 'visible')})", bold=True))
        if query:
            print(pal.paint("dim", f"  /{query} ({len(view_indices)}/{len(options)})"))
        for pos, orig_idx in enumerate(view_indices, start=1):
            rule, title, desc = options[orig_idx]
            direct = rule in hidden_rules
            covered = (not direct) and is_rule_covered_by_others(rule, hidden_rules)
            if direct:
                box = pal.paint("error", "[x]")
            elif covered:
                box = pal.paint("countdown", "[-]")
            else:
                box = pal.paint("success", "[ ]")
            print(f"  {pal.paint('accent', f'[{pos:2d}]')} {box} {pal.paint('unselected', title)} {pal.paint('dim', f'— {desc}')}")

        raw = _safe_input(pal.paint("dim", f"  {_msg('Номер, /поиск, c=сбросить, 0=назад', 'Number, /search, c=clear, 0=back')}: "))
        if raw is None:
            return
        val = raw.strip()
        if not val or val in ("0", "q", "Q"):
            return
        if val.startswith("/"):
            query = val[1:].strip()
            continue
        if val.lower() in ("c", "clear"):
            result["hidden_themes"] = []
            save_settings(result)
            query = ""
            continue
        if val.isdigit():
            pos = int(val)
            if 1 <= pos <= len(view_indices):
                rule = options[view_indices[pos - 1]][0]
                if rule in hidden_rules:
                    hidden_rules.remove(rule)
                else:
                    cand = hidden_rules + [rule]
                    if len(resolve_hidden_theme_ids(cand)) >= len(THEME_ORDER):
                        print(pal.paint("error", f"  {tr('ht_warn_all')}"))
                        continue
                    hidden_rules = cand
                result["hidden_themes"] = hidden_rules
                save_settings(result)
                continue
        print(pal.paint("error", f"  {_msg('Неверный выбор.', 'Invalid choice.')}"))


def _edit_theme_schedule_minimal(pal: AnsiPalette, result: dict[str, Any]) -> None:
    while True:
        enabled = bool(result.get("theme_schedule_enabled", False))
        schedule: dict[str, str] = dict(result.get("theme_schedule") or {})
        time_fmt = str(result.get("time_format", TIME_FORMAT))
        now = datetime.now()
        print()
        print(pal.paint("accent", f"  {tr('sched_heading')}", bold=True))
        state_txt = pal.paint("success", tr("on")) if enabled else pal.paint("dim", tr("off"))
        print(f"  {pal.paint('accent', '[1]')} {tr('sched_toggle_label')}: {state_txt}")
        print(f"  {pal.paint('accent', '[2]')} {tr('sched_presets_label')}")
        print(f"  {pal.paint('accent', '[3]')} {_msg('Назначить тему на час (0..23)', 'Assign theme to hour (0..23)')} ({len(schedule)}/24)")
        print(f"  {pal.paint('accent', '[4]')} {_msg('Показать текущее расписание (24ч)', 'Show 24h schedule')}")
        print(f"  {pal.paint('accent', '[5]')} {tr('sched_clear_label')}")
        print(f"  {pal.paint('accent', '[0]')} {_msg('Назад', 'Back')}")

        raw = _safe_input(pal.paint("dim", f"  {_msg('Выбор [0-5]', 'Choice [0-5]')}: "))
        if raw is None:
            return
        val = raw.strip()
        if not val or val in ("0", "q", "Q"):
            return
        if val == "1":
            result["theme_schedule_enabled"] = not enabled
            save_settings(result)
        elif val == "2":
            presets = get_theme_schedule_presets()
            picked = _pick_from_numbered_list(
                pal,
                tr("sched_presets_title"),
                [(p[0], p[1]) for p in presets],
            )
            if picked is not None:
                result["theme_schedule_enabled"] = True
                result["theme_schedule"] = dict(presets[picked][2])
                save_settings(result)
                print(pal.paint("success", f"  ✓ {presets[picked][0]}"))
        elif val == "3":
            h_raw = _safe_input(pal.paint("dim", f"  {_msg('Введи час (0-23)', 'Enter hour (0-23)')}: "))
            if h_raw is None or not h_raw.strip().isdigit():
                continue
            hour = int(h_raw.strip())
            if not (0 <= hour <= 23):
                print(pal.paint("error", f"  {_msg('Час должен быть от 0 до 23.', 'Hour must be 0..23.')}"))
                continue
            hidden_themes = result.get("hidden_themes", [])
            options = build_theme_picker_options(
                include_unset=True,
                include_app_theme=True,
                hidden_themes=hidden_themes,
                app_theme_spec=str(result.get("theme", DEFAULT_THEME)),
            )
            specs = [o[0] for o in options]
            cur_spec = schedule.get(str(hour), "")
            init_idx = specs.index(cur_spec) if cur_spec in specs else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("sched_hour_title", hour=format_hour_label(hour, time_fmt)),
                [(o[1], o[2]) for o in options],
                current_idx=init_idx,
                searchable=True,
            )
            if picked is not None:
                chosen_spec = specs[picked]
                if chosen_spec == "":
                    schedule.pop(str(hour), None)
                else:
                    schedule[str(hour)] = chosen_spec
                result["theme_schedule"] = schedule
                save_settings(result)
        elif val == "4":
            print()
            for h in range(24):
                lbl = format_hour_label(h, time_fmt)
                explicit = schedule.get(str(h))
                eff = resolve_schedule_for_hour(schedule, h, now, fallback=None, hidden_themes=result.get("hidden_themes"))
                eff_name = THEMES[eff].name if eff and eff in THEMES else tr("th_spec_app")
                exp_note = f" [{theme_spec_name(explicit)}]" if explicit else ""
                now_mark = pal.paint("countdown", " <-- now") if h == now.hour else ""
                print(f"    {pal.paint('accent', lbl)}  {pal.paint('unselected', eff_name)}{pal.paint('dim', exp_note)}{now_mark}")
        elif val == "5":
            result["theme_schedule"] = {}
            save_settings(result)
            print(pal.paint("success", f"  ✓ {tr('sched_clear_label')}"))


def run_minimal_settings_menu(
    users: list[str],
    persisted_settings: dict[str, Any],
    available_sessions: list[tuple[str, str]] | None = None,
    color_mode: str = "auto",
    lang_override: str | None = None,
) -> dict[str, Any]:
    """
    Минималистичное цветное меню настроек с реальным выбором (режим `-m -s`).
    Изменения сохраняются в settings.json сразу после выбора.
    """
    result = dict(persisted_settings) if persisted_settings else default_settings()
    if not users:
        users = [str(result.get("default_user", "user"))]
    sessions_list = (
        list(available_sessions)
        if available_sessions is not None
        else detect_sessions()
    )
    multi_user = len(users) > 1
    has_git = is_git_repo()
    use_color = should_use_color(color_mode)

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

    def _bool_str(val: bool, pal: AnsiPalette) -> str:
        return pal.paint("success", tr("yes")) if val else pal.paint("dim", tr("no"))

    def _timeout_str(sec: int) -> str:
        return tr("off") if sec <= 0 else tr("sec_short", n=sec)

    def _build_rows(pal: AnsiPalette) -> list[dict[str, Any]]:
        cur_lang = str(result.get("language", DEFAULT_LANGUAGE))
        timeout_val = int(result.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))
        sched_on = bool(result.get("theme_schedule_enabled", False))
        sched_cnt = len(result.get("theme_schedule") or {})
        hidden_sess = set(result.get("hidden_sessions", []))
        hidden_themes_rules = result.get("hidden_themes", [])
        rows: list[dict[str, Any]] = [
            {
                "key": "language",
                "label": tr("opt_language"),
                "value": LANGUAGE_NAMES.get(cur_lang, cur_lang),
                "enabled": True,
            },
            {
                "key": "theme",
                "label": tr("opt_theme"),
                "value": f"{pal.paint('greeting', theme_display_name(result))} {pal.swatch(effective_theme_id(result))}",
                "enabled": True,
            },
            {
                "key": "theme_schedule",
                "label": tr("opt_theme_schedule"),
                "value": (
                    pal.paint("success", tr("opt_theme_schedule_on", count=sched_cnt))
                    if sched_on
                    else pal.paint("dim", tr("off"))
                ),
                "enabled": True,
            },
            {
                "key": "hidden_themes",
                "label": tr("opt_hidden_themes"),
                "value": format_hidden_themes_summary(hidden_themes_rules),
                "enabled": True,
            },
            {
                "key": "time_format",
                "label": tr("opt_time_format"),
                "value": tr("opt_time_12h") if result.get("time_format", TIME_FORMAT) == "12h" else tr("opt_time_24h"),
                "enabled": True,
            },
            {
                "key": "show_seconds",
                "label": tr("opt_show_seconds"),
                "value": _bool_str(bool(result.get("show_seconds", True)), pal),
                "enabled": True,
            },
            {
                "key": "show_borders",
                "label": tr("opt_show_borders"),
                "value": _bool_str(bool(result.get("show_borders", SHOW_BORDERS)), pal),
                "enabled": True,
            },
            {
                "key": "border_style",
                "label": tr("opt_border_style"),
                "value": get_border_style_name(str(result.get("border_style", BORDER_STYLE))),
                "enabled": True,
            },
            {
                "key": "pointer_style",
                "label": tr("opt_pointer_style"),
                "value": str(result.get("pointer_style", POINTER_STYLE)),
                "enabled": True,
            },
            {
                "key": "hidden_sessions",
                "label": tr("opt_hidden_sessions"),
                "value": tr("all_shown") if not hidden_sess else tr("hidden_n_of_m", n=len(hidden_sess), m=len(sessions_list)),
                "enabled": bool(sessions_list),
            },
            {
                "key": "show_ascii_logo",
                "label": tr("opt_show_ascii_logo"),
                "value": _bool_str(bool(result.get("show_ascii_logo", True)), pal),
                "enabled": True,
            },
            {
                "key": "ascii_logo_style",
                "label": tr("opt_ascii_logo_style"),
                "value": get_ascii_style_name(str(result.get("ascii_logo_style", ASCII_LOGO_STYLE))),
                "enabled": bool(result.get("show_ascii_logo", True)),
            },
            {
                "key": "ascii_custom_text",
                "label": tr("opt_ascii_custom_text"),
                "value": f"«{result.get('ascii_custom_text', ASCII_CUSTOM_TEXT)}»",
                "enabled": bool(result.get("show_ascii_logo", True)),
            },
            {
                "key": "show_status_bar",
                "label": tr("opt_show_status_bar"),
                "value": _bool_str(bool(result.get("show_status_bar", True)), pal),
                "enabled": True,
            },
            {
                "key": "show_greeting",
                "label": tr("opt_show_greeting"),
                "value": _bool_str(bool(result.get("show_greeting", True)), pal),
                "enabled": True,
            },
            {
                "key": "show_session_type",
                "label": tr("opt_show_session_type"),
                "value": _bool_str(bool(result.get("show_session_type", True)), pal),
                "enabled": True,
            },
            {
                "key": "show_last_marker",
                "label": tr("opt_show_last_marker", marker=get_last_marker()),
                "value": _bool_str(bool(result.get("show_last_marker", True)), pal),
                "enabled": True,
            },
            {
                "key": "show_hints",
                "label": tr("opt_show_hints"),
                "value": _bool_str(bool(result.get("show_hints", SHOW_HINTS)), pal),
                "enabled": True,
            },
            {
                "key": "auto_select_timeout",
                "label": tr("opt_auto_select_timeout"),
                "value": _timeout_str(timeout_val),
                "enabled": True,
            },
        ]
        if multi_user:
            ask_always = bool(result.get("ask_user_always", False))
            rows.append(
                {
                    "key": "ask_user_always",
                    "label": tr("opt_ask_user_always"),
                    "value": _bool_str(ask_always, pal),
                    "enabled": True,
                }
            )
            rows.append(
                {
                    "key": "default_user",
                    "label": tr("opt_default_user"),
                    "value": "—" if ask_always else str(result.get("default_user", users[0])),
                    "enabled": not ask_always,
                }
            )
        rows.extend(
            [
                {
                    "key": "require_password",
                    "label": tr("opt_require_password"),
                    "value": _bool_str(bool(result.get("require_password", False)), pal),
                    "enabled": True,
                },
                {
                    "key": "git_update",
                    "label": tr("opt_git_update"),
                    "value": tr("opt_git_press_enter") if has_git else tr("opt_git_no_repo"),
                    "enabled": has_git,
                },
                {
                    "key": "reset_defaults",
                    "label": tr("opt_reset_defaults"),
                    "value": _msg("Сброс", "Reset"),
                    "enabled": True,
                },
            ]
        )
        return rows

    query = ""
    while True:
        if lang_override:
            set_language(lang_override)
        else:
            set_language(result.get("language"))

        active_theme = effective_theme_id(result)
        pal = AnsiPalette(active_theme, enabled=use_color)
        show_borders = bool(result.get("show_borders", SHOW_BORDERS))
        border_style = str(result.get("border_style", BORDER_STYLE))
        all_rows = _build_rows(pal)

        if query:
            view_indices = filter_indices(query, [(r["label"], r["value"]) for r in all_rows])
        else:
            view_indices = list(range(len(all_rows)))

        print()
        _print_banner(pal, _msg("botyaradm // Минимальные настройки (-m -s)", "botyaradm // Minimal Settings (-m -s)"), show_borders=show_borders, border_style=border_style)
        print(pal.paint("dim", f"  {_msg('Тема', 'Theme')}: {theme_display_name(result)}  |  {_msg('Файл', 'File')}: {SETTINGS_FILE}"))
        if query:
            print(pal.paint("countdown", f"  /{query} ({len(view_indices)}/{len(all_rows)})"))
        print()

        if not view_indices:
            print(pal.paint("error", f"  {tr('empty_search')}"))
        else:
            max_lbl = max((len(all_rows[i]["label"]) for i in view_indices), default=24)
            col_w = min(max_lbl + 2, 38)
            for pos, orig_idx in enumerate(view_indices, start=1):
                row = all_rows[orig_idx]
                num_tag = pal.paint("accent", f"[{pos:2d}]")
                lbl_padded = row["label"].ljust(col_w)
                if row["enabled"]:
                    lbl_str = pal.paint("unselected", lbl_padded)
                    val_str = row["value"] if "\033[" in str(row["value"]) else pal.paint("greeting", str(row["value"]))
                else:
                    lbl_str = pal.paint("dim", lbl_padded)
                    val_str = pal.paint("dim", str(row["value"]))
                print(f"  {num_tag} {lbl_str} {val_str}")

        print()
        prompt_hint = _msg(
            "Введи номер [1-{n}], /поиск, [r] обновить, [0/q] выход: ",
            "Enter number [1-{n}], /search, [r] redraw, [0/q] exit: ",
        ).format(n=len(view_indices))
        raw = _safe_input(pal.paint("accent", f"  {prompt_hint}"))
        if raw is None:
            return result
        cmd = raw.strip()
        if not cmd or cmd.lower() in ("r", "redraw"):
            continue
        if cmd in ("0", "q", "Q", "quit", "exit", "back", "назад"):
            return result
        if cmd.startswith("/"):
            query = cmd[1:].strip()
            continue
        if query and cmd.lower() in ("c", "clear"):
            query = ""
            continue

        chosen_row: dict[str, Any] | None = None
        if cmd.isdigit():
            pos = int(cmd)
            if 1 <= pos <= len(view_indices):
                chosen_row = all_rows[view_indices[pos - 1]]
            else:
                print(pal.paint("error", f"  {_msg('Номер вне диапазона.', 'Number out of range.')}"))
                continue
        else:
            matched = filter_indices(cmd, [(all_rows[i]["label"], str(all_rows[i]["key"])) for i in view_indices])
            if len(matched) == 1:
                chosen_row = all_rows[view_indices[matched[0]]]
            elif len(matched) > 1:
                query = cmd
                continue
            else:
                print(pal.paint("error", f"  {_msg('Неизвестная команда или настройка.', 'Unknown command or setting.')}"))
                continue

        if not chosen_row["enabled"]:
            print(pal.paint("dim", f"  {_msg('Этот параметр сейчас недоступен.', 'This option is currently disabled.')}"))
            continue

        key = chosen_row["key"]
        if key in bool_keys:
            result[key] = not bool(result.get(key, False))
            if key == "ask_user_always" and result[key] and result.get("default_user") not in users:
                result["default_user"] = users[0]
            save_settings(result)
            val_lbl = tr("yes") if result[key] else tr("no")
            print(pal.paint("success", f"  ✓ {chosen_row['label']} -> {val_lbl}"))
        elif key == "language":
            cur_l = str(result.get("language", DEFAULT_LANGUAGE))
            codes = [c for c, _n, _d in LANGUAGE_OPTIONS]
            init_idx = codes.index(cur_l) if cur_l in codes else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("lang_title"),
                [(n, d) for _c, n, d in LANGUAGE_OPTIONS],
                current_idx=init_idx,
            )
            if picked is not None:
                result["language"] = codes[picked]
                set_language(codes[picked])
                save_settings(result)
                print(pal.paint("success", f"  ✓ {LANGUAGE_NAMES.get(codes[picked], codes[picked])}"))
        elif key == "theme":
            hidden_themes = result.get("hidden_themes", [])
            options = build_theme_picker_options(include_unset=False, hidden_themes=hidden_themes)
            specs = [o[0] for o in options]
            cur_spec = str(result.get("theme", DEFAULT_THEME))
            init_idx = specs.index(cur_spec) if cur_spec in specs else 0
            swatch_ids = [resolve_theme_spec(s, hidden_themes=hidden_themes) for s in specs]
            picked = _pick_from_numbered_list(
                pal,
                tr("theme_title"),
                [(o[1], o[2]) for o in options],
                current_idx=init_idx,
                searchable=True,
                swatch_ids=swatch_ids,
            )
            if picked is not None:
                result["theme"] = specs[picked]
                save_settings(result)
                print(pal.paint("success", f"  ✓ {options[picked][1]}"))
        elif key == "theme_schedule":
            _edit_theme_schedule_minimal(pal, result)
        elif key == "hidden_themes":
            _edit_hidden_themes_minimal(pal, result)
        elif key == "time_format":
            cur_fmt = str(result.get("time_format", TIME_FORMAT))
            picked = _pick_from_numbered_list(
                pal,
                tr("opt_time_format"),
                [(tr("opt_time_24h"), "23:59"), (tr("opt_time_12h"), "11:59 PM")],
                current_idx=0 if cur_fmt == "24h" else 1,
            )
            if picked is not None:
                result["time_format"] = "24h" if picked == 0 else "12h"
                save_settings(result)
        elif key == "border_style":
            bstyles = get_border_styles()
            cur_bs = str(result.get("border_style", BORDER_STYLE))
            init_idx = BORDER_STYLE_IDS.index(cur_bs) if cur_bs in BORDER_STYLE_IDS else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("border_title"),
                [(name, desc) for _bid, name, desc in bstyles],
                current_idx=init_idx,
            )
            if picked is not None:
                result["border_style"] = BORDER_STYLE_IDS[picked]
                save_settings(result)
                print(pal.paint("success", f"  ✓ {bstyles[picked][1]}"))
        elif key == "pointer_style":
            styles = get_pointer_styles()
            syms = [s[0] for s in styles]
            cur_sym = str(result.get("pointer_style", POINTER_STYLE))
            init_idx = syms.index(cur_sym) if cur_sym in syms else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("pointer_title"),
                [(s[0], s[1]) for s in styles],
                current_idx=init_idx,
            )
            if picked is not None:
                result["pointer_style"] = syms[picked]
                save_settings(result)
        elif key == "hidden_sessions":
            _edit_hidden_sessions_minimal(pal, result, sessions_list)
        elif key == "ascii_logo_style":
            styles = get_ascii_logo_styles()
            ids = [s[0] for s in styles]
            cur_st = str(result.get("ascii_logo_style", ASCII_LOGO_STYLE))
            init_idx = ids.index(cur_st) if cur_st in ids else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("ascii_choose_style"),
                [(s[1], s[2]) for s in styles],
                current_idx=init_idx,
            )
            if picked is not None:
                chosen_id = ids[picked]
                result["ascii_logo_style"] = chosen_id
                save_settings(result)
                print()
                for line in get_ascii_logo(chosen_id, str(result.get("ascii_custom_text", ASCII_CUSTOM_TEXT))):
                    print("  " + pal.paint("accent", line))
        elif key == "ascii_custom_text":
            cur_txt = str(result.get("ascii_custom_text", ASCII_CUSTOM_TEXT))
            prompt_txt = _msg(
                f"Введи текст (до {ASCII_CUSTOM_MAX_LEN} симв., сейчас «{cur_txt}», пусто = отмена): ",
                f"Enter text (max {ASCII_CUSTOM_MAX_LEN} chars, current «{cur_txt}», empty = cancel): ",
            )
            new_raw = _safe_input(pal.paint("accent", f"  {prompt_txt}"))
            if new_raw is not None and new_raw.strip():
                cleaned = new_raw.strip()[:ASCII_CUSTOM_MAX_LEN]
                result["ascii_custom_text"] = cleaned
                result["ascii_logo_style"] = "custom"
                save_settings(result)
                print()
                for line in render_custom_text(cleaned):
                    print("  " + pal.paint("accent", line))
        elif key == "auto_select_timeout":
            opts = [(tr("off") if s == 0 else tr("sec_short", n=s), "") for s in AUTO_SELECT_TIMEOUT_OPTIONS]
            cur_t = int(result.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))
            init_idx = AUTO_SELECT_TIMEOUT_OPTIONS.index(cur_t) if cur_t in AUTO_SELECT_TIMEOUT_OPTIONS else -1
            print()
            print(pal.paint("accent", f"  {tr('opt_auto_select_timeout')}", bold=True))
            for idx_opt, (lbl, _) in enumerate(opts, start=1):
                mark = pal.paint("success", "* ") if idx_opt - 1 == init_idx else "  "
                print(f"  {mark}{pal.paint('accent', f'[{idx_opt}]')} {pal.paint('unselected', lbl)}")
            t_raw = _safe_input(pal.paint("dim", f"  {_msg('Номер [1-6] или секунды (0-300), 00=отмена', 'Number [1-6] or seconds (0-300), empty=back')}: "))
            if t_raw is not None and t_raw.strip():
                val = t_raw.strip()
                if val.isdigit():
                    num = int(val)
                    if 1 <= num <= len(AUTO_SELECT_TIMEOUT_OPTIONS):
                        result["auto_select_timeout"] = AUTO_SELECT_TIMEOUT_OPTIONS[num - 1]
                        save_settings(result)
                    elif 0 <= num <= 300:
                        result["auto_select_timeout"] = num
                        save_settings(result)
                    else:
                        print(pal.paint("error", f"  {_msg('Допустимо 0..300 сек.', 'Allowed range: 0..300 sec.')}"))
        elif key == "default_user":
            cur_u = str(result.get("default_user", users[0]))
            init_idx = users.index(cur_u) if cur_u in users else 0
            picked = _pick_from_numbered_list(
                pal,
                tr("default_user_title"),
                [(u, tr("system_user")) for u in users],
                current_idx=init_idx,
            )
            if picked is not None:
                result["default_user"] = users[picked]
                save_settings(result)
        elif key == "git_update":
            print(pal.paint("countdown", f"  {tr('git_checking_msg')}"))
            ok, msg, changed = run_git_update()
            print(pal.paint("success" if ok else "error", f"  {msg}"))
            if changed:
                result["__restart__"] = True
                return result
        elif key == "reset_defaults":
            if _confirm_yn(pal, _msg("Сбросить все настройки по умолчанию?", "Reset all settings to defaults?")):
                defaults = default_settings()
                defaults["setup_completed"] = True
                if users and defaults.get("default_user") not in users:
                    defaults["default_user"] = users[0]
                result.clear()
                result.update(defaults)
                set_language(result.get("language"))
                save_settings(result)
                print(pal.paint("success", f"  ✓ {_msg('Настройки сброшены.', 'Settings reset.')}"))


# ─── Минималистичный цветной выбор пользователя / пароля / DE/WM (-m) ────────


def select_minimal_user(
    users: list[str],
    user_settings: dict[str, Any],
    color_mode: str = "auto",
) -> str | None:
    """Инлайн-выбор пользователя в минимальном режиме."""
    pal = AnsiPalette(effective_theme_id(user_settings), enabled=should_use_color(color_mode))
    # Как и в curses-меню: недавно использованный пользователь — сверху.
    users = sort_users(list(users))
    last_user = get_last_user()
    default_user = str(user_settings.get("default_user", users[0]))
    def_idx = users.index(default_user) if default_user in users else 0

    print()
    print(pal.paint("accent", f"  {tr('user_menu_heading')}", bold=True))
    for idx, uname in enumerate(users, start=1):
        is_def = idx - 1 == def_idx
        mark = pal.paint("accent", f"{user_settings.get('pointer_style', POINTER_STYLE)} ") if is_def else "   "
        name_txt = pal.paint("selected" if is_def else "unselected", uname)
        notes = []
        if last_user is not None and uname == last_user:
            notes.append(_msg("посл. вход", "last used"))
        if is_def:
            notes.append(_msg("по умолч.", "default"))
        note = pal.paint("last", f" ({', '.join(notes)})") if notes else ""
        print(f"  {mark}{pal.paint('accent', f'[{idx}]')} {name_txt}{note}")

    while True:
        raw = _safe_input(pal.paint("dim", f"  {_msg('Пользователь', 'User')} [1-{len(users)}] (Enter={def_idx + 1}, q={_msg('выход', 'quit')}): "))
        if raw is None:
            return None
        val = raw.strip()
        if not val:
            return users[def_idx]
        if val.lower() in ("q", "quit", "exit"):
            return None
        if val.isdigit():
            pos = int(val)
            if 1 <= pos <= len(users):
                return users[pos - 1]
        if val in users:
            return val
        print(pal.paint("error", f"  {_msg('Пользователь не найден.', 'User not found.')}"))


def verify_minimal_password(
    username: str,
    verify_fn: Any,
    user_settings: dict[str, Any],
    color_mode: str = "auto",
    echo_input: bool = False,
    prompt_label: str | None = None,
    max_attempts: int = 3,
    on_auth_failure: Any = None,
    offer_password_change: bool = False,
) -> bool:
    """
    Минималистичная проверка пароля в стиле вывода терминала.

    `on_auth_failure(username, answer) -> str` позволяет объяснить причину
    отказа (пароль просрочен / учётка заблокирована) вместо постоянного
    «неверный пароль». `offer_password_change` даёт возможность сменить
    просроченный пароль прямо здесь (ввод «:passwd»).
    """
    pal = AnsiPalette(effective_theme_id(user_settings), enabled=should_use_color(color_mode))
    label = prompt_label or _msg(f"Пароль для {username}: ", f"Password for {username}: ")
    for attempt in range(max_attempts):
        try:
            if echo_input:
                answer = input(pal.paint("accent", label))
            else:
                answer = getpass.getpass(pal.paint("accent", label))
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if offer_password_change and answer.strip() == ":passwd":
            if _minimal_password_change(pal, username):
                continue
            print(pal.paint("dim", f"  {_msg('Отменено.', 'Cancelled.')}"))
            continue
        if verify_fn(username, answer):
            return True
        reason = ""
        if on_auth_failure is not None:
            try:
                reason = on_auth_failure(username, answer) or ""
            except Exception:
                reason = ""
        if reason:
            print(pal.paint("error", f"  {reason}"), file=sys.stderr)
        elif attempt + 1 < max_attempts:
            print(pal.paint("error", f"  {tr('pwd_invalid')}"))
        if attempt + 1 < max_attempts and offer_password_change:
            print(pal.paint("dim", f"  {_msg('Подсказка: :passwd — сменить пароль.', 'Hint: :passwd — change the password.')}"))
    if max_attempts > 1:
        print(pal.paint("error", f"  {_msg('Ошибка авторизации.', 'Authentication failed.')}"), file=sys.stderr)
    return False


def _minimal_password_change(pal: "AnsiPalette", username: str) -> bool:
    """Смена просроченного пароля в минималистичном режиме. True при успехе."""
    from password_change import change_password

    print(pal.paint("accent", f"  {tr('pwd_change_heading', user=username)}", bold=True))
    old = getpass.getpass(pal.paint("accent", f"  {tr('pwd_change_old_label')}: "))
    new = getpass.getpass(pal.paint("accent", f"  {tr('pwd_change_new_label')}: "))
    again = getpass.getpass(pal.paint("accent", f"  {tr('pwd_change_again_label')}: "))
    if new != again:
        print(pal.paint("error", f"  {tr('pwd_change_mismatch')}"))
        return False
    ok, err = change_password(username, old, new)
    if ok:
        print(pal.paint("success", f"  {tr('pwd_change_done')}"))
        return True
    print(pal.paint("error", f"  {err}"))
    return False


def _minimal_power_submenu(pal: AnsiPalette, dry_run: bool = False) -> bool:
    """Минималистичное меню питания. Возвращает True, если приложение должно завершиться."""
    actions = [
        ("reboot", tr("power_reboot_title"), tr("power_reboot_desc")),
        ("poweroff", tr("power_poweroff_title"), tr("power_poweroff_desc")),
        ("suspend", tr("power_suspend_title"), tr("power_suspend_desc")),
    ]
    print()
    print(pal.paint("accent", f"  {tr('power_heading')}", bold=True))
    for idx, (_act, title, desc) in enumerate(actions, start=1):
        print(f"  {pal.paint('accent', f'[{idx}]')} {pal.paint('unselected', title)} {pal.paint('dim', f'— {desc}')}")
    print(f"  {pal.paint('accent', '[0]')} {pal.paint('dim', tr('power_cancel_title'))}")

    raw = _safe_input(pal.paint("dim", f"  {_msg('Питание [0-3]', 'Power [0-3]')}: "))
    if raw is None:
        return False
    val = raw.strip()
    if not val or val in ("0", "q", "Q"):
        return False
    if not val.isdigit() or not (1 <= int(val) <= len(actions)):
        print(pal.paint("error", f"  {_msg('Неверный выбор.', 'Invalid choice.')}"))
        return False

    action, title, _desc = actions[int(val) - 1]
    if not _confirm_yn(pal, _msg(f"Подтвердить «{title}»?", f"Confirm \"{title}\"?")):
        return False

    if dry_run:
        print(pal.paint("countdown", f"  [dry-run] power action: {action}"))
        return False

    ok, err = execute_power_action(action)
    if not ok:
        print(pal.paint("error", f"  {err}"))
        return False
    return action in ("reboot", "poweroff")


def run_minimal_session_loop(
    users: list[str],
    selected_user: str,
    persisted_settings: dict[str, Any],
    runtime_overrides: dict[str, Any],
    all_sessions: list[tuple[str, str]],
    last_used_exec: str | None,
    greetd_session: Any = None,
    dry_run: bool = False,
    color_mode: str = "auto",
) -> int:
    """
    Главный цикл минималистичного цветного выбора DE/WM (`botyaradm -m`).
    Возвращает код выхода процесса.
    """
    use_color = should_use_color(color_mode)

    def _effective_cfg() -> dict[str, Any]:
        cfg = dict(persisted_settings)
        cfg.update(runtime_overrides)
        return cfg

    sessions_pool = list(all_sessions)

    while True:
        cfg = _effective_cfg()
        set_language(cfg.get("language"))
        theme_id = effective_theme_id(cfg)
        pal = AnsiPalette(theme_id, enabled=use_color)

        visible_sessions = _filter_sessions(sessions_pool, cfg)
        default_idx = 0
        if last_used_exec:
            for idx, (_name, cmd) in enumerate(visible_sessions):
                if cmd == last_used_exec:
                    default_idx = idx
                    break

        show_borders = bool(cfg.get("show_borders", SHOW_BORDERS))
        border_style = str(cfg.get("border_style", BORDER_STYLE))
        pointer = str(cfg.get("pointer_style", POINTER_STYLE))
        time_fmt = str(cfg.get("time_format", TIME_FORMAT))
        show_sec = bool(cfg.get("show_seconds", SHOW_SECONDS))
        show_status = bool(cfg.get("show_status_bar", SHOW_STATUS_BAR))
        show_greeting = bool(cfg.get("show_greeting", SHOW_GREETING))
        show_types = bool(cfg.get("show_session_type", SHOW_SESSION_TYPE))
        show_last = bool(cfg.get("show_last_marker", SHOW_LAST_MARKER))
        show_hints = bool(cfg.get("show_hints", SHOW_HINTS))

        print()
        _print_banner(pal, _msg("botyaradm // минимальный выбор DE/WM", "botyaradm // minimal DE/WM launcher"), show_borders=show_borders, border_style=border_style)

        if show_status:
            now_str = format_clock(time_fmt, show_sec)
            de_count = sum(1 for _n, cmd in visible_sessions if cmd != TTY_OPTION_EXEC)
            sessions_word = plural(de_count, "сессия", "сессии", "сессий", "session", "sessions")
            theme_title = get_theme(theme_id).name
            print(
                pal.paint(
                    "dim",
                    f"  [*] {now_str}  |  {_msg('Юзер', 'User')}: {selected_user}  |  {_msg('Тема', 'Theme')}: {theme_title}  |  {de_count} {sessions_word}",
                )
            )

        if show_greeting:
            print(pal.paint("greeting", f"  > {get_greeting(selected_user, lang=cfg.get('language'))}"))

        print()
        print(pal.paint("accent", f"  {tr('menu_choose_de')}:", bold=True))

        max_name_w = max((len(_session_label(n, c)) for n, c in visible_sessions), default=16)
        col_w = min(max_name_w + 2, 34)
        ptr_pad = " " * (len(pointer) + 1)

        for idx, (name, cmd) in enumerate(visible_sessions, start=1):
            is_def = (idx - 1) == default_idx
            is_last = last_used_exec is not None and cmd == last_used_exec
            is_tty = cmd == TTY_OPTION_EXEC

            ptr_txt = pal.paint("accent", f"{pointer} ") if is_def else ptr_pad
            num_txt = pal.paint("accent", f"[{idx:2d}]")
            label = _session_label(name, cmd)
            label_padded = label.ljust(col_w)

            if is_def:
                name_txt = pal.paint("selected", label_padded)
            elif is_tty:
                name_txt = pal.paint("tty", label_padded)
            else:
                name_txt = pal.paint("unselected", label_padded)

            badge_txt = f" {pal.session_badge(cmd)}" if show_types else ""
            last_txt = f" {pal.paint('last', get_last_marker())}" if (show_last and is_last) else ""
            print(f"  {ptr_txt}{num_txt} {name_txt}{badge_txt}{last_txt}")

        if show_hints:
            print()
            hints_txt = _msg(
                "  [Enter] Запуск по умолч.  [1-{n}] Выбор  [/имя] Поиск  [s] Настройки  [p] Питание  [r] Обновить  [q] TTY",
                "  [Enter] Launch default    [1-{n}] Pick    [/name] Search  [s] Settings  [p] Power    [r] Refresh   [q] TTY",
            ).format(n=len(visible_sessions))
            print(pal.paint("dim", hints_txt))

        def_label = _session_label(*visible_sessions[default_idx])
        prompt_txt = _msg(
            f"  Выбор (Enter = {default_idx + 1}: {def_label}): ",
            f"  Choose (Enter = {default_idx + 1}: {def_label}): ",
        )
        raw = _safe_input(pal.paint("accent", prompt_txt))
        if raw is None:
            print(pal.paint("dim", f"  {_msg('Отменено.', 'Cancelled.')}"))
            return 0

        choice = raw.strip()
        lower = choice.lower()

        if lower in ("q", "quit", "exit", "0"):
            print(pal.paint("dim", f"  {tr('cli_return_tty')}"))
            return 0

        if lower in ("r", "refresh"):
            raw_det = detect_sessions()
            sortable = [s for s in raw_det if s[1] != TTY_OPTION_EXEC]
            tty_entry = next((s for s in raw_det if s[1] == TTY_OPTION_EXEC), None)
            try:
                sortable = sort_sessions(sortable)
            except Exception:
                pass
            sessions_pool = sortable + ([tty_entry] if tty_entry else [])
            continue

        if lower in ("s", "settings", "w"):
            updated = run_minimal_settings_menu(
                users=users,
                persisted_settings=persisted_settings,
                available_sessions=sessions_pool,
                color_mode=color_mode,
                lang_override=runtime_overrides.get("language"),
            )
            persisted_settings.clear()
            persisted_settings.update(updated)
            if persisted_settings.pop("__restart__", False):
                from updater import restart_app
                if greetd_session is not None:
                    greetd_session.close()
                if not restart_app():
                    print(pal.paint("error", tr("cli_restart_failed")), file=sys.stderr)
                return 0
            continue

        if lower in ("p", "power"):
            if _minimal_power_submenu(pal, dry_run=dry_run):
                if greetd_session is not None:
                    greetd_session.close()
                return 0
            continue

        selected_session: tuple[str, str] | None = None
        if not choice:
            selected_session = visible_sessions[default_idx]
        elif choice.isdigit():
            pos = int(choice)
            if 1 <= pos <= len(visible_sessions):
                selected_session = visible_sessions[pos - 1]
            else:
                print(pal.paint("error", f"  {_msg('Номер вне диапазона.', 'Number out of range.')}"))
                continue
        else:
            q_txt = choice[1:].strip() if choice.startswith("/") else choice
            # Точное совпадение по имени или команде
            for name, cmd in visible_sessions:
                if q_txt.lower() in (_session_label(name, cmd).lower(), name.lower(), cmd.lower()):
                    selected_session = (name, cmd)
                    break
            if selected_session is None:
                corpus = [(_session_label(n, c), c) for n, c in visible_sessions]
                matched = filter_indices(q_txt, corpus)
                if len(matched) == 1:
                    selected_session = visible_sessions[matched[0]]
                elif len(matched) > 1:
                    print()
                    print(pal.paint("countdown", f"  {_msg('Найдено несколько сессий:', 'Multiple matches found:')}"))
                    for m_pos, m_idx in enumerate(matched, start=1):
                        m_name, m_cmd = visible_sessions[m_idx]
                        print(f"    {pal.paint('accent', f'[{m_pos}]')} {pal.paint('unselected', _session_label(m_name, m_cmd))} {pal.session_badge(m_cmd)}")
                    sub = _safe_input(pal.paint("dim", f"  {_msg('Уточни номер [1-{n}] (Enter=1, 0=назад)', 'Pick [1-{n}] (Enter=1, 0=back)')}: ".format(n=len(matched))))
                    if sub is None:
                        return 0
                    sub_s = sub.strip()
                    if sub_s in ("0", "q", "Q"):
                        continue
                    if not sub_s:
                        selected_session = visible_sessions[matched[0]]
                    elif sub_s.isdigit() and 1 <= int(sub_s) <= len(matched):
                        selected_session = visible_sessions[matched[int(sub_s) - 1]]
                    else:
                        continue
                else:
                    print(pal.paint("error", f"  {_msg('Сессия не найдена.', 'Session not found.')}"))
                    continue

        display_name, exec_cmd = selected_session
        label = _session_label(display_name, exec_cmd)
        stype = get_session_type(exec_cmd)

        if dry_run:
            print()
            print(pal.paint("success", f"  [dry-run] {_msg('Запуск сессии', 'Session launch simulation')}:"))
            print(f"    {pal.paint('dim', 'Session:')}  {pal.paint('accent', label)}")
            print(f"    {pal.paint('dim', 'Command:')}  {pal.paint('unselected', exec_cmd)}")
            print(f"    {pal.paint('dim', 'Type:')}     {stype}")
            print(f"    {pal.paint('dim', 'User:')}     {selected_user}")
            print(f"    {pal.paint('dim', 'Greetd:')}   {greetd_session is not None}")
            if exec_cmd != TTY_OPTION_EXEC:
                print(f"    {pal.paint('dim', 'XDG env:')}  {', '.join(get_session_desktop_env(exec_cmd, stype))}")
            return 0

        if greetd_session is not None:
            ok, launch_err = launch_greetd(
                greetd_session,
                exec_cmd,
                display_name,
                username=selected_user,
            )
            if ok:
                return 0
            print(pal.paint("error", f"  {launch_err}"))
            if greetd_session.state != "ready":
                try:
                    re_state = greetd_session.begin(selected_user)
                except Exception:
                    re_state = "error"
                if re_state != "ready":
                    return 1
            continue

        print(pal.paint("success", f"  >>> {_msg('Запуск', 'Launching')}: {label} [{exec_cmd}]"))
        launch(exec_cmd, display_name, username=selected_user)
        return 0
