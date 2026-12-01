"""CLI helpers and subcommands for botyaradm."""
from __future__ import annotations

import curses
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

from ascii_art import (
    ASCII_CUSTOM_MAX_LEN,
    ASCII_LOGO_STYLE_IDS,
    get_ascii_logo,
    get_ascii_logo_styles,
)
from auth import get_account_state, get_current_username
from config import (
    ASCII_CUSTOM_TEXT,
    ASCII_LOGO_STYLE,
    BOOT_MARKER_FILE,
    BOTYARADM_DIR,
    HISTORY_FILE,
    SETTINGS_FILE,
    TTY_OPTION_EXEC,
    atomic_write_text,
)
from detector import get_session_type
from fuzzy_search import filter_indices
from greetd_ipc import has_greetd_socket, is_greetd_mode, was_session_launched_this_boot
from history import _load_raw as load_history_raw
from i18n import SUPPORTED_LANGUAGES, get_last_marker, get_tty_option_name, tr
from launcher import execute_power_action
from minimal_ui import AnsiPalette, _confirm_yn, _is_ru, _msg
from settings import default_settings, load_settings, save_settings, settings_exists
from themes import (
    LIGHT_THEME_IDS,
    THEME_FAMILIES,
    THEME_ORDER,
    THEMES,
    build_random_theme_options,
    effective_theme_id,
    get_theme,
    get_theme_description,
    get_theme_schedule_state,
    is_light_theme,
    is_valid_theme_spec,
    resolve_hidden_theme_ids,
    resolve_theme_spec,
    theme_display_name,
)
from tui_utils import BORDER_STYLE_IDS
from updater import is_git_repo, run_git_update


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
            stdscr.addnstr(
                y,
                2,
                ("> " if index == selected else "  ") + name,
                max(0, width - 3),
                curses.A_REVERSE if index == selected else 0,
            )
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
        idx = curses.wrapper(_choose, available)
    except curses.error as exc:
        print(f"botyaradm: could not open editor selector: {exc}")
        return 2
    if idx is None:
        return 0
    chosen = available[idx]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    return subprocess.call([shutil.which(chosen) or chosen, str(path)])


# ─── Резолверы аргументов CLI ──────────────────────────────────────────────────


def resolve_theme_cli_arg(raw_value: str) -> str | None:
    """Разрешает ID, имя или нечёткий запрос темы в валидную спецификацию."""
    val = (raw_value or "").strip()
    if not val:
        return None
    if is_valid_theme_spec(val):
        return val
    low = val.lower()
    if is_valid_theme_spec(low):
        return low
    for tid in THEME_ORDER:
        if THEMES[tid].name.lower() == low:
            return tid
    rand_opts = build_random_theme_options()
    for spec, name, _desc in rand_opts:
        if name.lower() == low:
            return spec
    # Попробуем нечёткий поиск через botyaramatch
    candidates: list[tuple[str, str]] = [
        (tid, f"{THEMES[tid].name} {tid}") for tid in THEME_ORDER
    ]
    matched = filter_indices(val, candidates)
    if matched:
        return THEME_ORDER[matched[0]]
    return None


def resolve_session_cli_arg(
    raw_value: str,
    sessions: list[tuple[str, str]],
) -> tuple[str, str] | None:
    """Разрешает имя или exec-команду сессии из списка доступных."""
    val = (raw_value or "").strip()
    if not val or not sessions:
        return None
    low = val.lower()
    if low in ("tty", "__tty__", "console"):
        for s in sessions:
            if s[1] == TTY_OPTION_EXEC:
                return s
    for name, cmd in sessions:
        if cmd.lower() == low or name.lower() == low:
            return (name, cmd)
    corpus = [(name, cmd) for name, cmd in sessions]
    matched = filter_indices(val, corpus)
    if matched:
        return sessions[matched[0]]
    return None


def _parse_bool_str(val: str) -> bool | None:
    low = val.strip().lower()
    if low in ("1", "true", "yes", "y", "on", "да", "д", "вкл"):
        return True
    if low in ("0", "false", "no", "n", "off", "нет", "н", "выкл"):
        return False
    return None


def apply_set_pairs(
    settings_dict: dict[str, Any],
    pairs: list[str],
    users: list[str],
) -> tuple[bool, list[str], str]:
    """Применяет список `key=value` к словарю настроек с валидацией."""
    defaults = default_settings()
    allowed_keys = set(defaults.keys()) - {"theme_schedule"}
    bool_keys = {
        "setup_completed",
        "ask_user_always",
        "require_password",
        "theme_schedule_enabled",
        "show_seconds",
        "show_borders",
        "show_ascii_logo",
        "show_status_bar",
        "show_greeting",
        "show_session_type",
        "show_last_marker",
        "show_hints",
    }
    changed_keys: list[str] = []

    for pair in pairs:
        if "=" not in pair:
            return False, [], _msg(
                f"Неверный формат '{pair}': ожидается KEY=VALUE",
                f"Invalid format '{pair}': expected KEY=VALUE",
            )
        key_raw, val_raw = pair.split("=", 1)
        key = key_raw.strip().lower()
        val = val_raw.strip()

        if key not in allowed_keys:
            return False, [], _msg(
                f"Неизвестный ключ настройки: '{key}'",
                f"Unknown setting key: '{key}'",
            )

        if key in bool_keys:
            parsed = _parse_bool_str(val)
            if parsed is None:
                return False, [], _msg(
                    f"Неверное логическое значение для {key}: '{val}' (используй true/false)",
                    f"Invalid boolean for {key}: '{val}' (use true/false)",
                )
            settings_dict[key] = parsed
        elif key == "language":
            low = val.lower()
            if low not in SUPPORTED_LANGUAGES:
                return False, [], _msg(
                    f"Неподдерживаемый язык '{val}' (доступно: {', '.join(SUPPORTED_LANGUAGES)})",
                    f"Unsupported language '{val}' (available: {', '.join(SUPPORTED_LANGUAGES)})",
                )
            settings_dict[key] = low
        elif key == "theme":
            resolved = resolve_theme_cli_arg(val)
            if resolved is None:
                return False, [], _msg(
                    f"Неизвестная тема '{val}' (см. --list-themes)",
                    f"Unknown theme '{val}' (see --list-themes)",
                )
            settings_dict[key] = resolved
        elif key == "time_format":
            low = val.lower()
            if low in ("24", "24h"):
                settings_dict[key] = "24h"
            elif low in ("12", "12h"):
                settings_dict[key] = "12h"
            else:
                return False, [], _msg(
                    f"Неверный формат времени '{val}' (используй 24h или 12h)",
                    f"Invalid time_format '{val}' (use 24h or 12h)",
                )
        elif key == "pointer_style":
            if not val or len(val) > 4:
                return False, [], _msg(
                    "pointer_style должен быть от 1 до 4 символов",
                    "pointer_style must be 1..4 characters",
                )
            settings_dict[key] = val
        elif key == "border_style":
            low = val.lower()
            if low not in BORDER_STYLE_IDS:
                return False, [], _msg(
                    f"Неизвестный стиль рамок '{val}' (доступно: {', '.join(BORDER_STYLE_IDS)})",
                    f"Unknown border_style '{val}' (available: {', '.join(BORDER_STYLE_IDS)})",
                )
            settings_dict[key] = low
        elif key == "ascii_logo_style":
            low = val.lower()
            if low not in ASCII_LOGO_STYLE_IDS:
                return False, [], _msg(
                    f"Неизвестный стиль логотипа '{val}' (доступно: {', '.join(ASCII_LOGO_STYLE_IDS)})",
                    f"Unknown ascii_logo_style '{val}' (available: {', '.join(ASCII_LOGO_STYLE_IDS)})",
                )
            settings_dict[key] = low
        elif key == "ascii_custom_text":
            if not val:
                return False, [], _msg(
                    "ascii_custom_text не может быть пустым",
                    "ascii_custom_text cannot be empty",
                )
            settings_dict[key] = val[:ASCII_CUSTOM_MAX_LEN]
        elif key == "auto_select_timeout":
            try:
                sec = int(val)
            except ValueError:
                return False, [], _msg(
                    f"auto_select_timeout должен быть целым числом 0..300: '{val}'",
                    f"auto_select_timeout must be an integer 0..300: '{val}'",
                )
            if not (0 <= sec <= 300):
                return False, [], _msg(
                    "auto_select_timeout должен быть в диапазоне 0..300",
                    "auto_select_timeout must be within 0..300",
                )
            settings_dict[key] = sec
        elif key == "default_user":
            if not val:
                return False, [], _msg(
                    "default_user не может быть пустым",
                    "default_user cannot be empty",
                )
            if users and val not in users:
                return False, [], _msg(
                    f"Пользователь '{val}' не найден среди системных ({', '.join(users)})",
                    f"User '{val}' not found among system users ({', '.join(users)})",
                )
            settings_dict[key] = val
        elif key in ("hidden_sessions", "hidden_themes"):
            if not val or val.lower() in ("none", "clear", "[]"):
                settings_dict[key] = []
            elif val.startswith("["):
                try:
                    loaded = json.loads(val)
                    if not isinstance(loaded, list):
                        raise ValueError
                    settings_dict[key] = [str(x) for x in loaded]
                except ValueError:
                    return False, [], _msg(f"Невалидный JSON-список для {key}", f"Invalid JSON list for {key}")
            else:
                settings_dict[key] = [item.strip() for item in val.split(",") if item.strip()]

        if key not in changed_keys:
            changed_keys.append(key)

    return True, changed_keys, ""


# ─── CLI-команды ──────────────────────────────────────────────────────────────


def cmd_config_path(as_json: bool, pal: AnsiPalette) -> int:
    data = {
        "config_dir": str(BOTYARADM_DIR),
        "settings_file": str(SETTINGS_FILE),
        "settings_exists": SETTINGS_FILE.is_file(),
        "history_file": str(HISTORY_FILE),
        "history_exists": HISTORY_FILE.is_file(),
        "boot_marker_file": str(BOOT_MARKER_FILE),
    }
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    print(pal.paint("accent", "botyaradm // paths", bold=True))
    print(f"  {pal.paint('dim', 'BOTYARADM_DIR:')}    {pal.paint('unselected', data['config_dir'])}")
    print(f"  {pal.paint('dim', 'SETTINGS_FILE:')}    {pal.paint('unselected', data['settings_file'])} ({pal.paint('success' if data['settings_exists'] else 'dim', 'exists' if data['settings_exists'] else 'missing')})")
    print(f"  {pal.paint('dim', 'HISTORY_FILE:')}     {pal.paint('unselected', data['history_file'])} ({pal.paint('success' if data['history_exists'] else 'dim', 'exists' if data['history_exists'] else 'missing')})")
    print(f"  {pal.paint('dim', 'BOOT_MARKER_FILE:')} {pal.paint('unselected', data['boot_marker_file'])}")
    return 0


def cmd_show_config(persisted_settings: dict[str, Any], as_json: bool, pal: AnsiPalette) -> int:
    if as_json:
        print(json.dumps(persisted_settings, indent=2, ensure_ascii=False))
        return 0
    print(pal.paint("accent", f"botyaradm // settings ({SETTINGS_FILE})", bold=True))
    for k, v in persisted_settings.items():
        val_txt = json.dumps(v, ensure_ascii=False)
        color_role = "success" if v is True else ("dim" if v is False else "unselected")
        print(f"  {pal.paint('accent', f'{k}:'.ljust(25))} {pal.paint(color_role, val_txt)}")
    return 0


def cmd_get_setting(effective_settings: dict[str, Any], key: str, as_json: bool, pal: AnsiPalette) -> int:
    norm_key = key.strip().lower()
    if norm_key not in effective_settings:
        print(pal.paint("error", _msg(f"Ключ не найден: {key}", f"Key not found: {key}")), file=sys.stderr)
        return 2
    val = effective_settings[norm_key]
    if as_json:
        print(json.dumps({norm_key: val}, indent=2, ensure_ascii=False))
    elif isinstance(val, (dict, list)):
        print(json.dumps(val, ensure_ascii=False))
    else:
        print(val)
    return 0


def cmd_set_settings(
    persisted_settings: dict[str, Any],
    pairs: list[str],
    users: list[str],
    as_json: bool,
    dry_run: bool,
    pal: AnsiPalette,
) -> int:
    candidate = dict(persisted_settings)
    ok, changed, err = apply_set_pairs(candidate, pairs, users)
    if not ok:
        print(pal.paint("error", f"botyaradm: {err}"), file=sys.stderr)
        return 2
    if not dry_run:
        save_settings(candidate)
    reloaded = load_settings() if not dry_run else candidate
    if as_json:
        print(json.dumps({"dry_run": dry_run, "updated": {k: reloaded.get(k) for k in changed}}, indent=2, ensure_ascii=False))
        return 0
    prefix = "[dry-run] " if dry_run else ""
    for k in changed:
        print(pal.paint("success", f"{prefix}✓ {k} = {json.dumps(reloaded.get(k), ensure_ascii=False)}"))
    return 0


def cmd_reset_settings(users: list[str], assume_yes: bool, dry_run: bool, pal: AnsiPalette) -> int:
    if not assume_yes and not dry_run:
        if not _confirm_yn(pal, _msg("Сбросить settings.json к значениям по умолчанию?", "Reset settings.json to defaults?")):
            print(pal.paint("dim", _msg("Отменено.", "Cancelled.")))
            return 0
    if dry_run:
        print(pal.paint("countdown", f"[dry-run] Would reset {SETTINGS_FILE} to defaults"))
        return 0
    defaults = default_settings()
    defaults["setup_completed"] = settings_exists()
    if users and defaults.get("default_user") not in users:
        defaults["default_user"] = users[0]
    save_settings(defaults)
    print(pal.paint("success", _msg(f"Настройки сброшены: {SETTINGS_FILE}", f"Settings reset: {SETTINGS_FILE}")))
    return 0


def cmd_export_config(persisted_settings: dict[str, Any], target_path: str, pal: AnsiPalette) -> int:
    payload = json.dumps(persisted_settings, indent=2, ensure_ascii=False) + "\n"
    if target_path == "-":
        sys.stdout.write(payload)
        return 0
    dest = Path(target_path).expanduser()
    if not atomic_write_text(dest, payload):
        print(pal.paint("error", _msg(f"Не удалось записать файл: {dest}", f"Failed to write file: {dest}")), file=sys.stderr)
        return 1
    print(pal.paint("success", _msg(f"Настройки экспортированы в {dest}", f"Settings exported to {dest}")))
    return 0


def cmd_import_config(source_path: str, assume_yes: bool, dry_run: bool, pal: AnsiPalette) -> int:
    try:
        if source_path == "-":
            raw = sys.stdin.read()
        else:
            src = Path(source_path).expanduser()
            if not src.is_file():
                print(pal.paint("error", _msg(f"Файл не найден: {src}", f"File not found: {src}")), file=sys.stderr)
                return 2
            raw = src.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(pal.paint("error", _msg(f"Ошибка чтения конфига: {exc}", f"Failed to parse config: {exc}")), file=sys.stderr)
        return 2

    if not assume_yes and not dry_run and source_path != "-":
        if not _confirm_yn(pal, _msg(f"Импортировать настройки из {source_path}?", f"Import settings from {source_path}?")):
            print(pal.paint("dim", _msg("Отменено.", "Cancelled.")))
            return 0

    if dry_run:
        print(pal.paint("countdown", f"[dry-run] Validated config from {source_path} ({len(data)} keys)"))
        return 0
    save_settings(data)
    print(pal.paint("success", _msg(f"Настройки импортированы в {SETTINGS_FILE}", f"Settings imported to {SETTINGS_FILE}")))
    return 0


def cmd_list_sessions(
    all_sessions: list[tuple[str, str]],
    effective_settings: dict[str, Any],
    last_used_exec: str | None,
    as_json: bool,
    pal: AnsiPalette,
) -> int:
    hidden = set(effective_settings.get("hidden_sessions", []))
    hist = load_history_raw()
    rows = []
    for name, cmd in all_sessions:
        stype = get_session_type(cmd)
        label = get_tty_option_name() if cmd == TTY_OPTION_EXEC else name
        info = hist.get(cmd, {}) if isinstance(hist, dict) else {}
        rows.append(
            {
                "name": label,
                "exec": cmd,
                "type": stype,
                "hidden": cmd in hidden,
                "last_used": last_used_exec == cmd,
                "launches": int(info.get("count", 0)) if isinstance(info, dict) else 0,
            }
        )
    if as_json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0

    print(pal.paint("accent", f"botyaradm // sessions ({len(rows)})", bold=True))
    for idx, row in enumerate(rows, start=1):
        badge = pal.session_badge(row["exec"])
        name_txt = pal.paint("dim" if row["hidden"] else "unselected", row["name"].ljust(26))
        cmd_txt = pal.paint("dim", f"[{row['exec']}]")
        tags = []
        if row["last_used"]:
            tags.append(pal.paint("last", get_last_marker()))
        if row["hidden"]:
            tags.append(pal.paint("error", "[hidden]"))
        if row["launches"] > 0:
            tags.append(pal.paint("dim", f"×{row['launches']}"))
        extra = (" " + " ".join(tags)) if tags else ""
        print(f"  {pal.paint('accent', f'[{idx:2d}]')} {name_txt} {badge} {cmd_txt}{extra}")
    return 0


def _theme_family_of(tid: str) -> str | None:
    for fam, members in THEME_FAMILIES.items():
        if tid in members:
            return fam
    return None


def cmd_list_themes(effective_settings: dict[str, Any], as_json: bool, pal: AnsiPalette) -> int:
    active_id = effective_theme_id(effective_settings)
    hidden_ids = resolve_hidden_theme_ids(effective_settings.get("hidden_themes"))
    if as_json:
        items = [
            {
                "id": tid,
                "name": THEMES[tid].name,
                "description": get_theme_description(tid),
                "tone": "light" if is_light_theme(tid) else "dark",
                "family": _theme_family_of(tid),
                "hidden": tid in hidden_ids,
                "active": tid == active_id,
            }
            for tid in THEME_ORDER
        ]
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 0

    print(pal.paint("accent", f"botyaradm // themes ({len(THEME_ORDER)}, {len(LIGHT_THEME_IDS)} light)", bold=True))
    for idx, tid in enumerate(THEME_ORDER, start=1):
        t = THEMES[tid]
        is_active = tid == active_id
        is_hidden = tid in hidden_ids
        tone = tr("th_tone_light") if is_light_theme(tid) else tr("th_tone_dark")
        mark = pal.paint("success", "*") if is_active else " "
        swatch = pal.swatch(tid)
        id_col = pal.paint("selected" if is_active else "accent", tid.ljust(20))
        name_col = pal.paint("dim" if is_hidden else "unselected", t.name.ljust(22))
        tone_col = pal.paint("countdown" if is_light_theme(tid) else "dim", f"[{tone}]")
        hid_col = pal.paint("error", " [hidden]") if is_hidden else ""
        print(f" {mark}{pal.paint('dim', f'{idx:2d}.')} {swatch} {id_col} {name_col} {tone_col}{hid_col}")

    print()
    print(pal.paint("dim", f"  {_msg('Случайные режимы (-t):', 'Random specs (-t):')} random, random_light, random_dark, random_family:<name>"))
    return 0


def cmd_list_users(users: list[str], effective_settings: dict[str, Any], as_json: bool, pal: AnsiPalette) -> int:
    current = get_current_username()
    def_user = str(effective_settings.get("default_user", ""))
    if as_json:
        print(
            json.dumps(
                {
                    "users": [
                        {
                            "username": u,
                            "current": u == current,
                            "default": u == def_user,
                        }
                        for u in users
                    ],
                    "ask_user_always": bool(effective_settings.get("ask_user_always", False)),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(pal.paint("accent", f"botyaradm // users ({len(users)})", bold=True))
    for idx, u in enumerate(users, start=1):
        tags = []
        if u == def_user:
            tags.append(pal.paint("success", "[default]"))
        if u == current:
            tags.append(pal.paint("accent", "[current]"))
        tag_str = (" " + " ".join(tags)) if tags else ""
        print(f"  {pal.paint('accent', f'[{idx}]')} {pal.paint('unselected', u)}{tag_str}")
    return 0


def cmd_list_ascii(effective_settings: dict[str, Any], pal: AnsiPalette) -> int:
    cur_style = str(effective_settings.get("ascii_logo_style", ASCII_LOGO_STYLE))
    custom_txt = str(effective_settings.get("ascii_custom_text", ASCII_CUSTOM_TEXT))
    print(pal.paint("accent", "botyaradm // ASCII logo styles", bold=True))
    for style_id, name, desc in get_ascii_logo_styles():
        mark = pal.paint("success", "*") if style_id == cur_style else " "
        print()
        print(f" {mark} {pal.paint('accent', style_id, bold=True)} — {pal.paint('unselected', name)} {pal.paint('dim', f'({desc})')}")
        for line in get_ascii_logo(style_id, custom_txt):
            print("   " + pal.paint("accent", line))
    return 0


def cmd_preview_logo(style_arg: str, effective_settings: dict[str, Any], pal: AnsiPalette) -> int:
    style_id = (
        str(effective_settings.get("ascii_logo_style", ASCII_LOGO_STYLE))
        if style_arg == "__current__"
        else style_arg.strip().lower()
    )
    if style_id not in ASCII_LOGO_STYLE_IDS:
        print(
            pal.paint("error", f"Unknown logo style '{style_id}'. Available: {', '.join(ASCII_LOGO_STYLE_IDS)}"),
            file=sys.stderr,
        )
        return 2
    custom_txt = str(effective_settings.get("ascii_custom_text", ASCII_CUSTOM_TEXT))
    for line in get_ascii_logo(style_id, custom_txt):
        print(pal.paint("accent", line))
    return 0


def cmd_history(as_json: bool, pal: AnsiPalette) -> int:
    raw = load_history_raw()
    entries = []
    for cmd, info in raw.items():
        if not isinstance(info, dict):
            continue
        ts = float(info.get("last_used", 0) or 0)
        entries.append(
            {
                "name": str(info.get("name", cmd)),
                "exec": cmd,
                "count": int(info.get("count", 0) or 0),
                "last_used": ts,
                "last_used_iso": _dt.datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts > 0 else None,
            }
        )
    entries.sort(key=lambda x: (-x["last_used"], -x["count"]))
    if as_json:
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return 0
    print(pal.paint("accent", f"botyaradm // launch history ({len(entries)})", bold=True))
    if not entries:
        print(pal.paint("dim", f"  {_msg('История запусков пуста.', 'Launch history is empty.')}"))
        return 0
    for idx, item in enumerate(entries, start=1):
        when = item["last_used_iso"] or "—"
        cmd_col = f"[{item['exec']}]".ljust(22)
        cnt_col = f"×{item['count']}".ljust(5)
        print(
            f"  {pal.paint('accent', f'[{idx:2d}]')} "
            f"{pal.paint('unselected', item['name'].ljust(24))} "
            f"{pal.paint('dim', cmd_col)} "
            f"{pal.paint('success', cnt_col)} "
            f"{pal.paint('dim', when)}"
        )
    return 0


def cmd_clear_history(assume_yes: bool, dry_run: bool, pal: AnsiPalette) -> int:
    if not assume_yes and not dry_run:
        if not _confirm_yn(pal, _msg("Очистить историю запусков (history.json)?", "Clear launch history (history.json)?")):
            print(pal.paint("dim", _msg("Отменено.", "Cancelled.")))
            return 0
    if dry_run:
        print(pal.paint("countdown", f"[dry-run] Would clear {HISTORY_FILE}"))
        return 0
    atomic_write_text(HISTORY_FILE, "{}\n")
    print(pal.paint("success", _msg("История запусков очищена.", "Launch history cleared.")))
    return 0


def cmd_status(
    effective_settings: dict[str, Any],
    users: list[str],
    all_sessions: list[tuple[str, str]],
    last_used_exec: str | None,
    as_json: bool,
    pal: AnsiPalette,
) -> int:
    active_theme = effective_theme_id(effective_settings)
    base_theme_name, scheduled_theme_name = get_theme_schedule_state(effective_settings)
    hidden_sess = set(effective_settings.get("hidden_sessions", []))
    visible_de_count = sum(1 for _n, c in all_sessions if c != TTY_OPTION_EXEC and c not in hidden_sess)
    data = {
        "config_dir": str(BOTYARADM_DIR),
        "settings_file": str(SETTINGS_FILE),
        "settings_exists": settings_exists(),
        "setup_completed": bool(effective_settings.get("setup_completed", False)),
        "language": effective_settings.get("language"),
        "theme_spec": effective_settings.get("theme"),
        "effective_theme": active_theme,
        "theme_display": theme_display_name(effective_settings),
        "theme_schedule_enabled": bool(effective_settings.get("theme_schedule_enabled", False)),
        "scheduled_theme": scheduled_theme_name,
        "default_user": effective_settings.get("default_user"),
        "detected_users": users,
        "require_password": bool(effective_settings.get("require_password", False)),
        "auto_select_timeout": effective_settings.get("auto_select_timeout"),
        "sessions_total": len(all_sessions),
        "sessions_visible_de": visible_de_count,
        "last_used_exec": last_used_exec,
        "greetd_socket": os.environ.get("GREETD_SOCK", "") or None,
        "greetd_socket_ready": has_greetd_socket(),
        "returned_from_session_boot": was_session_launched_this_boot(),
    }
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print(pal.paint("accent", "botyaradm // status", bold=True))
    print(f"  {pal.paint('dim', 'Config dir:')}      {pal.paint('unselected', data['config_dir'])}")
    print(f"  {pal.paint('dim', 'Settings file:')}   {pal.paint('unselected', data['settings_file'])} ({'exists' if data['settings_exists'] else 'default'})")
    print(f"  {pal.paint('dim', 'Setup done:')}      {pal.paint('success' if data['setup_completed'] else 'countdown', str(data['setup_completed']))}")
    print(f"  {pal.paint('dim', 'Language:')}        {pal.paint('unselected', str(data['language']))}")
    print(f"  {pal.paint('dim', 'Theme:')}           {pal.swatch(active_theme)} {pal.paint('unselected', data['theme_display'])} {pal.paint('dim', f'[{active_theme}]')}")
    print(f"  {pal.paint('dim', 'Base / Sched:')}    {base_theme_name} / {scheduled_theme_name or 'off'}")
    print(f"  {pal.paint('dim', 'User / All:')}      {pal.paint('unselected', str(data['default_user']))} ({', '.join(users)})")
    print(f"  {pal.paint('dim', 'Password:')}        {pal.paint('unselected', str(data['require_password']))}")
    print(f"  {pal.paint('dim', 'Autostart:')}       {pal.paint('unselected', str(data['auto_select_timeout']))}s")
    print(f"  {pal.paint('dim', 'DE/WM visible:')}   {pal.paint('unselected', str(visible_de_count))} / {len(all_sessions)} total")
    print(f"  {pal.paint('dim', 'Last used:')}       {pal.paint('last', str(last_used_exec or 'none'))}")
    print(f"  {pal.paint('dim', 'greetd sock:')}     {pal.paint('success' if data['greetd_socket_ready'] else 'dim', str(data['greetd_socket'] or 'not set'))}")
    return 0


def cmd_doctor(
    effective_settings: dict[str, Any],
    users: list[str],
    all_sessions: list[tuple[str, str]],
    as_json: bool,
    pal: AnsiPalette,
) -> int:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str, warn: bool = False) -> None:
        checks.append({"check": name, "status": "ok" if ok else ("warn" if warn else "fail"), "detail": detail})

    add("python", sys.version_info >= (3, 10), f"{sys.version.split()[0]}")
    try:
        import curses as _c  # noqa: F401
        add("curses", True, "available")
    except ImportError as exc:
        add("curses", False, f"unavailable: {exc}")

    tty_ok = sys.stdin.isatty() and sys.stdout.isatty()
    add("tty", tty_ok, "interactive TTY" if tty_ok else "not a TTY", warn=not tty_ok)

    gui_active = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    add("display_env", not gui_active, "GUI session active" if gui_active else "clean TTY (no DISPLAY/WAYLAND_DISPLAY)", warn=gui_active)

    dir_writable = os.access(BOTYARADM_DIR, os.W_OK) if BOTYARADM_DIR.exists() else os.access(BOTYARADM_DIR.parent, os.W_OK)
    add("config_dir", dir_writable, f"{BOTYARADM_DIR} ({'writable' if dir_writable else 'read-only'})", warn=not dir_writable)

    if SETTINGS_FILE.is_file():
        try:
            json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            add("settings_json", True, f"valid ({SETTINGS_FILE})")
        except (OSError, json.JSONDecodeError) as exc:
            add("settings_json", False, f"invalid: {exc}")
    else:
        add("settings_json", True, "not created yet (using defaults)", warn=True)

    startx_bin = shutil.which("startx")
    add("startx", startx_bin is not None, startx_bin or "not found (needed for X11)", warn=startx_bin is None)

    greetd_bin = shutil.which("greetd")
    add("greetd_bin", greetd_bin is not None, greetd_bin or "not installed", warn=True)
    add("greetd_sock", has_greetd_socket(), os.environ.get("GREETD_SOCK", "") or "GREETD_SOCK not set", warn=True)

    su_bin = shutil.which("su")
    add("su", su_bin is not None, su_bin or "not found", warn=su_bin is None)

    # ── «Запрашивать пароль при входе» в режиме greetd ──
    # В greetd пароль спрашивает сам демон, поэтому настройка работает только
    # если в /etc/pam.d/greetd стоит хук pam_nopasswd.py (его ставит
    # greetd-install.sh). Без хука экран ввода пароля появляется всегда.
    require_password = bool(effective_settings.get("require_password", False))
    pam_file = Path("/etc/pam.d/greetd")
    pam_hook = False
    try:
        pam_hook = pam_file.is_file() and "pam_nopasswd.py" in pam_file.read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError:
        pam_hook = False
    if require_password:
        add("pam_passwordless_hook", True, "not needed (password is requested)", warn=True)
    else:
        add(
            "pam_passwordless_hook",
            pam_hook,
            f"{pam_file}: {'hook installed' if pam_hook else 'hook missing → greetd will ask for a password anyway (re-run greetd-install.sh)'}",
            warn=not pam_hook,
        )
    if pam_hook:
        group_members: list[str] = []
        try:
            import grp

            group_members = list(grp.getgrnam("botyaradm-nopasswd").gr_mem)
        except (KeyError, ImportError):
            group_members = []
        add(
            "pam_nopasswd_group",
            bool(group_members),
            "botyaradm-nopasswd: " + (", ".join(group_members) if group_members else "empty (nobody can log in without a password)"),
            warn=not group_members,
        )

    # ── Состояние учётных записей: просроченный пароль ломает и DM, и SSH ──
    try:
        expired_users = [
            u
            for u in users
            if get_account_state(u) in ("password_expired", "account_expired")
        ]
    except Exception:
        expired_users = []
    add(
        "password_expiry",
        not expired_users,
        "all accounts valid"
        if not expired_users
        else "expired password: "
        + ", ".join(expired_users)
        + " (this also blocks SSH — change it with the [F2] screen or `passwd`)",
        warn=bool(expired_users),
    )

    git_bin = shutil.which("git")
    add("git", git_bin is not None and is_git_repo(), f"{git_bin or 'no git'}; repo={'yes' if is_git_repo() else 'no'}", warn=True)

    power_tool = shutil.which("systemctl") or shutil.which("loginctl")
    add("power_utils", power_tool is not None, power_tool or "no systemctl/loginctl", warn=power_tool is None)

    de_count = sum(1 for _n, c in all_sessions if c != TTY_OPTION_EXEC)
    add("sessions", de_count > 0, f"{de_count} DE/WM + TTY", warn=de_count == 0)
    add("users", len(users) > 0, f"{len(users)} ({', '.join(users)})")

    if as_json:
        print(json.dumps({"checks": checks}, indent=2, ensure_ascii=False))
        return 0 if all(c["status"] != "fail" for c in checks) else 1

    print(pal.paint("accent", "botyaradm // doctor", bold=True))
    has_fail = False
    for c in checks:
        st = c["status"]
        if st == "ok":
            badge = pal.paint("success", "[ OK ]")
        elif st == "warn":
            badge = pal.paint("countdown", "[WARN]")
        else:
            badge = pal.paint("error", "[FAIL]")
            has_fail = True
        print(f"  {badge} {pal.paint('unselected', c['check'].ljust(16))} {pal.paint('dim', c['detail'])}")
    return 1 if has_fail else 0


def cmd_update(pal: AnsiPalette) -> int:
    print(pal.paint("countdown", tr("git_checking_msg")))
    ok, msg, _changed = run_git_update()
    print(pal.paint("success" if ok else "error", msg))
    return 0 if ok else 1


def cmd_power(action: str, assume_yes: bool, dry_run: bool, pal: AnsiPalette) -> int:
    act = action.strip().lower()
    if act not in ("reboot", "poweroff", "suspend"):
        print(pal.paint("error", tr("power_unknown_action", action=action)), file=sys.stderr)
        return 2
    if dry_run:
        print(pal.paint("countdown", f"[dry-run] Would execute power action: {act}"))
        return 0
    if not assume_yes:
        if not _confirm_yn(pal, _msg(f"Выполнить действие питания '{act}'?", f"Execute power action '{act}'?")):
            print(pal.paint("dim", _msg("Отменено.", "Cancelled.")))
            return 0
    ok, err = execute_power_action(act)
    if not ok:
        print(pal.paint("error", err), file=sys.stderr)
        return 1
    return 0
