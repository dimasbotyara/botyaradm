"""
config.py — Константы, пути, цвета.
Все настройки проекта собраны здесь.
"""

from pathlib import Path

# ─── Пути ──────────────────────────────────────────────
# Корень конфигурации botyaradm
BOTYARADM_DIR = Path.home() / ".config" / "botyaradm"

# Файл истории запусков
HISTORY_FILE = BOTYARADM_DIR / "history.json"

# Файл пользовательских настроек (setup wizard)
SETTINGS_FILE = BOTYARADM_DIR / "settings.json"

# ─── Пользователь ─────────────────────────────────────
USERNAME = "dimasbotyara"

# ─── Таймаут автозапуска (секунды) ─────────────────────
AUTO_SELECT_TIMEOUT = 5

# ─── Пути к .desktop файлам сессий ─────────────────────
XSESSION_DIRS = [
    Path("/usr/share/xsessions"),
]

WAYLAND_SESSION_DIRS = [
    Path("/usr/share/wayland-sessions"),
]

# ─── Известные DE/WM как fallback (команда → название) ─
# Используется если .desktop файлы не найдены
KNOWN_SESSIONS = {
    "startxfce4":    "XFCE",
    "i3":            "i3wm",
    "sway":          "Sway (Wayland)",
    "openbox-session": "Openbox",
    "bspwm":         "bspwm",
    "dwm":           "dwm",
    "awesome":       "Awesome",
    "herbstluftwm":  "herbstluftwm",
    "qtile start":   "Qtile",
    "hyprland":      "Hyprland (Wayland)",
    "startplasma-x11":   "KDE Plasma (X11)",
    "startplasma-wayland": "KDE Plasma (Wayland)",
    "gnome-session":  "GNOME",
    "cinnamon-session": "Cinnamon",
    "mate-session":   "MATE",
    "budgie-desktop": "Budgie",
    "enlightenment_start": "Enlightenment",
    "startlxqt":     "LXQt",
    "lxsession":     "LXDE",
    "startfluxbox":  "Fluxbox",
    "icewm-session": "IceWM",
    "river":         "River (Wayland)",
    "labwc":         "LabWC (Wayland)",
    "wayfire":       "Wayfire (Wayland)",
    "jwm":           "JWM",
    "fvwm3":         "FVWM3",
    "leftwm":        "LeftWM",
    "spectrwm":      "spectrwm",
    "xmonad":        "XMonad",
    "stumpwm":       "StumpWM",
    "cwm":           "cwm",
    "wmaker":        "Window Maker",
    "2bwm":          "2bwm",
    "berry":         "berry",
    "dk":            "dk",
    "sowm":          "sowm",
    "tinywm":        "TinyWM",
}

# ─── Настройки TUI (curses) ───────────────────────────
SHOW_ASCII_LOGO   = True               # Показывать ASCII-логотип в шапке
ASCII_LOGO_STYLE  = "classic"          # Стиль ASCII-логотипа (classic, block, slant, mini, cyber, linux, cat, arch, custom)
ASCII_CUSTOM_TEXT = "BOTYARADM"        # Пользовательский текст для генератора ASCII-арта
SHOW_SESSION_TYPE = True               # Показывать теги [X11] / [Wayland] / [TTY]
SHOW_STATUS_BAR   = True               # Показывать строку статуса (время, юзер, сессии)
SHOW_BORDERS      = True               # Показывать обводку (рамки) у всех меню
SHOW_GREETING     = True               # Показывать приветствие в главном меню
SHOW_SECONDS      = True               # Показывать секунды в часах
SHOW_HINTS        = True               # Показывать подсказки клавиш внизу
SHOW_LAST_MARKER  = True               # Показывать маркер *посл. у последней сессии
LAST_MARKER       = "*посл."           # Текст маркера последней сессии
TIME_FORMAT       = "24h"              # Формат времени: "24h" или "12h"
POINTER_STYLE     = ">>"               # Указатель выбранного пункта
DEFAULT_THEME     = "botyaradm_classic" # Тема по умолчанию до прохождения мастера
DEFAULT_LANGUAGE  = "ru"               # Язык интерфейса по умолчанию ("ru" или "en")

# Доступные варианты указателя: (символ, описание)
POINTER_STYLES: list[tuple[str, str]] = [
    (">>", "Классический двойной (>>) "),
    (">",  "Одинарный (>)"),
    ("->", "Стрелка ASCII (->)"),
    ("=>", "Двойная стрелка (=>)"),
    ("*",  "Звёздочка (*)"),
    ("::", "Двоеточие (::)"),
    ("#",  "Решётка (#)"),
    ("»",  "Двойная стрелка Unicode (»)"),
    ("▸",  "Треугольник Unicode (▸)"),
    ("➜",  "Жирная стрелка Unicode (➜)"),
    ("•",  "Точка Unicode (•)"),
]

# Варианты таймаута автозапуска (в секундах; 0 — выключен)
AUTO_SELECT_TIMEOUT_OPTIONS: list[int] = [0, 3, 5, 10, 15, 30]

# ─── Цвета (имена цветов curses) ──────────────────────
# Доступны: black, red, green, yellow, blue, magenta, cyan, white, default
COLOR_GREETING   = "white"
COLOR_SELECTED   = "blue"
COLOR_UNSELECTED = "cyan"              # голубой
COLOR_COUNTDOWN  = "white"
COLOR_TTY_OPTION = "cyan"
COLOR_ACCENT     = "cyan"

# ─── Названия специальных пунктов / маркеров ───────────
TTY_OPTION_NAME      = "Продолжить в TTY"
TTY_OPTION_EXEC      = "__tty__"         # Маркер выхода в TTY
SETTINGS_OPTION_EXEC = "__settings__"    # Маркер открытия меню настроек (клавиша `w`)
POWER_OPTION_EXEC    = "__power__"       # Маркер открытия меню питания (клавиша `p`)
