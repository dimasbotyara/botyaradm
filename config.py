"""
config.py — Константы, пути, цвета.
Все настройки проекта собраны здесь.
"""

import os
import sys
from pathlib import Path


SYSTEM_STATE_DIR = Path("/var/lib/botyaradm")


def _is_writable_target(target: Path) -> bool:
    """Проверяет, можно ли создать/записать директорию target."""
    probe = target
    while not probe.exists():
        parent = probe.parent
        if parent == probe:
            return False
        probe = parent
    return os.access(probe, os.W_OK | os.X_OK)


def _resolve_botyaradm_dir() -> Path:
    """
    Определяет единую рабочую директорию настроек и истории botyaradm:
      1. Переменная окружения BOTYARADM_CONFIG_DIR (явное переопределение).
      2. Системная директория /var/lib/botyaradm (если существует и доступна) —
         единый конфиг и для greetd, и для ручного запуска команды `botyaradm`
         из TTY, и для системного сервиса (без раздвоения настроек!).
      3. В режиме greetd без /var/lib/botyaradm — домашняя папка greeter
         (если доступна на запись), иначе /tmp/botyaradm-<uid>.
      4. Локальная пользовательская установка — ~/.config/botyaradm.
    """
    env_override = os.environ.get("BOTYARADM_CONFIG_DIR", "").strip()
    if env_override:
        return Path(env_override).expanduser()

    if SYSTEM_STATE_DIR.is_dir() and os.access(SYSTEM_STATE_DIR, os.R_OK | os.X_OK):
        if os.access(SYSTEM_STATE_DIR, os.W_OK) or (SYSTEM_STATE_DIR / "settings.json").is_file():
            return SYSTEM_STATE_DIR

    in_greetd = bool(os.environ.get("GREETD_SOCK")) or any(
        arg.lower() == "--greetd" for arg in sys.argv[1:]
    )
    if in_greetd:
        home_cfg = Path.home() / ".config" / "botyaradm"
        if _is_writable_target(home_cfg):
            return home_cfg

        return Path(f"/tmp/botyaradm-{os.getuid()}")

    return Path.home() / ".config" / "botyaradm"


# ─── Пути ──────────────────────────────────────────────
# Корень конфигурации botyaradm
BOTYARADM_DIR = _resolve_botyaradm_dir()

# Файл истории запусков
HISTORY_FILE = BOTYARADM_DIR / "history.json"

# Файл истории выбора пользователей (для сортировки: последние — сверху)
USER_HISTORY_FILE = BOTYARADM_DIR / "users.json"

# Файл пользовательских настроек (setup wizard)
SETTINGS_FILE = BOTYARADM_DIR / "settings.json"

# Маркер запуска сессии в рамках текущей загрузки ядра (boot_id)
BOOT_MARKER_FILE = BOTYARADM_DIR / ".last_boot_id"


def atomic_write_text(target: Path, content: str) -> bool:
    """
    Атомарно записывает текстовый файл через уникальный временный файл и rename().
    Для общей директории /var/lib/botyaradm выставляет права 0666, чтобы и
    пользователь greeter, и обычный пользователь в TTY работали с единым конфигом
    без ошибок прав (в том числе при sysctl fs.protected_regular=2).
    """
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False

    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    is_shared = (target.parent == SYSTEM_STATE_DIR) or (BOTYARADM_DIR == SYSTEM_STATE_DIR)
    try:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        tmp_path.write_text(content, encoding="utf-8")
        if is_shared:
            try:
                tmp_path.chmod(0o666)
            except OSError:
                pass
        tmp_path.replace(target)
        return True
    except OSError:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        return False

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
BORDER_STYLE      = "classic"          # Стиль рамок (classic, single, rounded, double, heavy, dashed, blocks, ascii_double, minimal_line)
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
