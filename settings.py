"""
settings.py — Хранение и загрузка настроек botyaradm (~/.config/botyaradm/settings.json).
"""

import json
from typing import Any

from config import (
    ASCII_CUSTOM_TEXT,
    ASCII_LOGO_STYLE,
    AUTO_SELECT_TIMEOUT,
    BORDER_STYLE,
    BOTYARADM_DIR,
    DEFAULT_LANGUAGE,
    DEFAULT_THEME,
    POINTER_STYLE,
    SETTINGS_FILE,
    SHOW_ASCII_LOGO,
    SHOW_BORDERS,
    SHOW_GREETING,
    SHOW_HINTS,
    SHOW_LAST_MARKER,
    SHOW_SECONDS,
    SHOW_SESSION_TYPE,
    SHOW_STATUS_BAR,
    TIME_FORMAT,
    USERNAME,
    atomic_write_text,
)
from ascii_art import ASCII_CUSTOM_MAX_LEN, ASCII_LOGO_STYLE_IDS
from i18n import SUPPORTED_LANGUAGES
from themes import (
    THEME_ORDER,
    is_valid_hidden_theme_rule,
    is_valid_schedule_spec,
    is_valid_theme_spec,
    resolve_hidden_theme_ids,
)
from tui_utils import BORDER_STYLE_IDS


def default_settings() -> dict[str, Any]:
    """Возвращает словарь настроек по умолчанию."""
    return {
        "setup_completed": False,
        "language": DEFAULT_LANGUAGE,            # "ru" | "en"
        "ask_user_always": False,
        "default_user": USERNAME,
        "require_password": False,
        "theme": DEFAULT_THEME,
        # ─── Расписание и фильтрация тем ───────────────
        "theme_schedule_enabled": False,         # Включить переключение тем по часам
        "theme_schedule": {},                    # {"0".."23": spec темы} (id / random* / app_theme)
        "hidden_themes": [],                     # Список правил скрытия тем (фильтры + theme_id)
        # ─── Отображение и интерфейс ───────────────────
        "time_format": TIME_FORMAT,              # "24h" | "12h"
        "show_seconds": SHOW_SECONDS,            # Показывать секунды в часах
        "show_borders": SHOW_BORDERS,            # Показывать обводку (рамки) у всех меню
        "border_style": BORDER_STYLE,            # Стиль рамок меню (classic, rounded, double, ...)
        "pointer_style": POINTER_STYLE,          # Указатель выбранного пункта (>>, >, ->, ...)
        "show_ascii_logo": SHOW_ASCII_LOGO,      # Показывать ASCII-логотип
        "ascii_logo_style": ASCII_LOGO_STYLE,    # Стиль ASCII-логотипа
        "ascii_custom_text": ASCII_CUSTOM_TEXT,  # Текст для генератора ASCII-арта
        "show_status_bar": SHOW_STATUS_BAR,      # Показывать строку статуса
        "show_greeting": SHOW_GREETING,          # Показывать приветствие
        "show_session_type": SHOW_SESSION_TYPE,  # Показывать теги [X11]/[Wayland]/[TTY]
        "show_last_marker": SHOW_LAST_MARKER,    # Показывать маркер *посл.
        "show_hints": SHOW_HINTS,                # Показывать подсказки клавиш внизу
        # ─── Поведение и сессии ────────────────────────
        "auto_select_timeout": AUTO_SELECT_TIMEOUT,  # Таймаут автозапуска (0 = выкл)
        "hidden_sessions": [],                   # Список exec_cmd скрытых DE/WM
    }


def _normalize_settings(data: dict[str, Any]) -> dict[str, Any]:
    """Приводит загруженные настройки к корректным типам и допустимым значениям."""
    defaults = default_settings()
    merged = dict(defaults)
    for key in defaults:
        if key in data:
            merged[key] = data[key]

    if merged.get("language") not in SUPPORTED_LANGUAGES:
        merged["language"] = DEFAULT_LANGUAGE

    if not isinstance(merged.get("theme"), str) or not is_valid_theme_spec(merged["theme"]):
        merged["theme"] = DEFAULT_THEME

    if merged.get("time_format") not in ("24h", "12h"):
        merged["time_format"] = TIME_FORMAT

    # Расписание тем: ключи — часы "0".."23", значения — корректные spec (вкл. app_theme).
    raw_schedule = merged.get("theme_schedule")
    schedule: dict[str, str] = {}
    if isinstance(raw_schedule, dict):
        for key, spec in raw_schedule.items():
            try:
                hour = int(key)
            except (TypeError, ValueError):
                continue
            if 0 <= hour <= 23 and isinstance(spec, str) and is_valid_schedule_spec(spec):
                schedule[str(hour)] = spec
    merged["theme_schedule"] = schedule

    # Правила скрытия тем: только валидные, без дубликатов, с гарантией ≥1 видимой темы.
    raw_hidden_themes = merged.get("hidden_themes")
    clean_hidden_themes: list[str] = []
    if isinstance(raw_hidden_themes, list):
        seen_rules: set[str] = set()
        for rule in raw_hidden_themes:
            if (
                isinstance(rule, str)
                and rule not in seen_rules
                and is_valid_hidden_theme_rule(rule)
            ):
                candidate = clean_hidden_themes + [rule]
                if len(resolve_hidden_theme_ids(candidate)) < len(THEME_ORDER):
                    clean_hidden_themes.append(rule)
                    seen_rules.add(rule)
    merged["hidden_themes"] = clean_hidden_themes

    pointer = merged.get("pointer_style")
    if not isinstance(pointer, str) or not pointer.strip() or len(pointer) > 4:
        merged["pointer_style"] = POINTER_STYLE

    b_style = merged.get("border_style")
    if not isinstance(b_style, str) or b_style not in BORDER_STYLE_IDS:
        merged["border_style"] = BORDER_STYLE

    logo_style = merged.get("ascii_logo_style")
    if not isinstance(logo_style, str) or logo_style not in ASCII_LOGO_STYLE_IDS:
        merged["ascii_logo_style"] = ASCII_LOGO_STYLE

    custom_text = merged.get("ascii_custom_text")
    if not isinstance(custom_text, str) or not custom_text.strip():
        merged["ascii_custom_text"] = ASCII_CUSTOM_TEXT
    else:
        merged["ascii_custom_text"] = custom_text.strip()[:ASCII_CUSTOM_MAX_LEN]

    try:
        timeout = int(merged.get("auto_select_timeout", AUTO_SELECT_TIMEOUT))
        if timeout < 0 or timeout > 300:
            timeout = AUTO_SELECT_TIMEOUT
        merged["auto_select_timeout"] = timeout
    except (TypeError, ValueError):
        merged["auto_select_timeout"] = AUTO_SELECT_TIMEOUT

    hidden = merged.get("hidden_sessions")
    if not isinstance(hidden, list):
        merged["hidden_sessions"] = []
    else:
        merged["hidden_sessions"] = [
            str(item) for item in hidden if isinstance(item, str) and item.strip()
        ]

    for bool_key in (
        "setup_completed",
        "ask_user_always",
        "require_password",
        "show_seconds",
        "show_borders",
        "show_ascii_logo",
        "show_status_bar",
        "show_greeting",
        "show_session_type",
        "show_last_marker",
        "show_hints",
        "theme_schedule_enabled",
    ):
        merged[bool_key] = bool(merged[bool_key])

    return merged


def settings_exists() -> bool:
    """Проверяет существование файла настроек."""
    return SETTINGS_FILE.is_file()


def load_settings() -> dict[str, Any]:
    """
    Загружает настройки из settings.json.
    При отсутствии или повреждении файла возвращает значения по умолчанию.
    """
    defaults = default_settings()
    if not SETTINGS_FILE.is_file():
        return defaults

    try:
        raw = SETTINGS_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return defaults
    except (OSError, json.JSONDecodeError, ValueError):
        return defaults

    return _normalize_settings(data)


def is_setup_completed() -> bool:
    """Возвращает True, если мастер первоначальной настройки уже пройден."""
    if not settings_exists():
        return False
    return bool(load_settings().get("setup_completed", False))


def save_settings(data: dict[str, Any]) -> None:
    """Атомарно сохраняет настройки в settings.json."""
    payload = _normalize_settings(data)
    atomic_write_text(
        SETTINGS_FILE,
        json.dumps(payload, indent=2, ensure_ascii=False),
    )
