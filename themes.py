"""
themes.py — Коллекция цветовых тем оформления для botyaradm (curses TUI).

Поддерживает:
  - 256-цветную палитру (xterm-256color, alacritty, kitty, foot, tmux и др.)
  - Настоящую 16-цветную 24-битную RGB-палитру на Linux TTY (/dev/tty1..63, TERM=linux)
    через ESC ] P с автоматическим восстановлением палитры через ESC ] R
  - Улучшенный fallback на 8 базовых цветов для остальных терминалов
  - Монохромный режим, если терминал не поддерживает цвета
"""

import atexit
import curses
import os
import random
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from i18n import get_language, tr

_KDGETMODE = 0x4B3B
_KD_TEXT_MODES = (0x00, 0x02, 0x03)  # KD_TEXT, KD_TEXT0, KD_TEXT1

_ANSI_16_RGB: tuple[tuple[int, int, int], ...] = (
    (0x00, 0x00, 0x00),
    (0x80, 0x00, 0x00),
    (0x00, 0x80, 0x00),
    (0x80, 0x80, 0x00),
    (0x00, 0x00, 0x80),
    (0x80, 0x00, 0x80),
    (0x00, 0x80, 0x80),
    (0xC0, 0xC0, 0xC0),
    (0x80, 0x80, 0x80),
    (0xFF, 0x00, 0x00),
    (0x00, 0xFF, 0x00),
    (0xFF, 0xFF, 0x00),
    (0x00, 0x00, 0xFF),
    (0xFF, 0x00, 0xFF),
    (0x00, 0xFF, 0xFF),
    (0xFF, 0xFF, 0xFF),
)
_CUBE_LEVELS: tuple[int, ...] = (0x00, 0x5F, 0x87, 0xAF, 0xD7, 0xFF)

_tty_palette_active = False


@dataclass(frozen=True)
class Theme:
    """Описание цветовой темы TUI."""

    id: str
    name: str
    description: str
    # 256-цветные индексы (0..255), -1 означает цвет фона терминала по умолчанию
    palette_256: dict[str, int]
    # 8-цветный fallback (curses.COLOR_*)
    palette_8: dict[str, int]
    # Необязательный цвет фона всего окна в 256-цветном режиме (-1 = прозрачный/дефолтный)
    window_bg_256: int = -1
    # Базовый цвет текста на этом фоне (для светлых тем)
    window_fg_256: int = -1
    # Необязательный цвет фона и текста окна в 8-цветном режиме (для светлых тем)
    window_bg_8: int = -1
    window_fg_8: int = -1


# ─── Каталог тем (39 тем) ────────────────────────────
_THEMES_LIST: list[Theme] = [
    Theme(
        id="botyaradm_classic",
        name="botyaradm Classic",
        description="Фирменный голубой и глубокий синий",
        palette_256={
            "accent": 51,
            "border": 39,
            "greeting": 255,
            "selected_fg": 255,
            "selected_bg": 27,
            "unselected": 87,
            "tty": 117,
            "dim": 246,
            "countdown": 220,
            "tag_x11": 82,
            "tag_wayland": 177,
            "tag_tty": 245,
            "last": 220,
            "error": 196,
            "success": 82,
        },
        palette_8={
            "accent": curses.COLOR_CYAN,
            "border": curses.COLOR_CYAN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="pacman",
        name="Pacman (Arch Linux)",
        description="Arch Blue (#1793D1) и жёлтый Pacman",
        palette_256={
            "accent": 39,
            "border": 33,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 226,
            "unselected": 75,
            "tty": 117,
            "dim": 245,
            "countdown": 226,
            "tag_x11": 39,
            "tag_wayland": 226,
            "tag_tty": 244,
            "last": 226,
            "error": 196,
            "success": 46,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_CYAN,
            "tag_wayland": curses.COLOR_YELLOW,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="ayu_dark",
        name="Ayu Dark",
        description="Золотистый янтарь, бирюза и тёплый кремовый",
        palette_256={
            "accent": 214,
            "border": 172,
            "greeting": 253,
            "selected_fg": 16,
            "selected_bg": 214,
            "unselected": 81,
            "tty": 114,
            "dim": 243,
            "countdown": 221,
            "tag_x11": 114,
            "tag_wayland": 183,
            "tag_tty": 244,
            "last": 214,
            "error": 203,
            "success": 114,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_YELLOW,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_YELLOW,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="ayu_mirage",
        name="Ayu Mirage",
        description="Мягкий янтарный, мятный и морской синий",
        palette_256={
            "accent": 215,
            "border": 74,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 215,
            "unselected": 117,
            "tty": 150,
            "dim": 245,
            "countdown": 222,
            "tag_x11": 150,
            "tag_wayland": 182,
            "tag_tty": 245,
            "last": 215,
            "error": 203,
            "success": 150,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_CYAN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="ayu_light",
        name="Ayu Light",
        description="Светлая бумага, янтарный акцент и кобальт",
        window_bg_256=255,
        window_fg_256=236,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 166,
            "border": 33,
            "greeting": 235,
            "selected_fg": 255,
            "selected_bg": 166,
            "unselected": 25,
            "tty": 28,
            "dim": 244,
            "countdown": 166,
            "tag_x11": 28,
            "tag_wayland": 127,
            "tag_tty": 244,
            "last": 166,
            "error": 160,
            "success": 28,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_RED,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_RED,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_RED,
            "tag_x11": curses.COLOR_BLUE,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_BLUE,
        },
    ),
    Theme(
        id="gruvbox_dark",
        name="Gruvbox Dark",
        description="Тёплый ретро-оранжевый, горчица и аква",
        palette_256={
            "accent": 208,
            "border": 172,
            "greeting": 223,
            "selected_fg": 235,
            "selected_bg": 214,
            "unselected": 108,
            "tty": 142,
            "dim": 244,
            "countdown": 214,
            "tag_x11": 142,
            "tag_wayland": 175,
            "tag_tty": 244,
            "last": 208,
            "error": 167,
            "success": 142,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_RED,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_YELLOW,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="gruvbox_material",
        name="Gruvbox Material",
        description="Спокойный терракотовый, шалфей и песок",
        palette_256={
            "accent": 209,
            "border": 142,
            "greeting": 223,
            "selected_fg": 235,
            "selected_bg": 142,
            "unselected": 109,
            "tty": 214,
            "dim": 245,
            "countdown": 214,
            "tag_x11": 142,
            "tag_wayland": 175,
            "tag_tty": 245,
            "last": 209,
            "error": 167,
            "success": 142,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_GREEN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_GREEN,
            "unselected": curses.COLOR_YELLOW,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="gruvbox_light",
        name="Gruvbox Light",
        description="Светлый пергамент, охра и лесная зелень",
        window_bg_256=230,
        window_fg_256=237,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 130,
            "border": 166,
            "greeting": 236,
            "selected_fg": 230,
            "selected_bg": 166,
            "unselected": 24,
            "tty": 64,
            "dim": 243,
            "countdown": 130,
            "tag_x11": 64,
            "tag_wayland": 96,
            "tag_tty": 243,
            "last": 124,
            "error": 124,
            "success": 64,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_RED,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_RED,
            "tty": curses.COLOR_BLUE,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_RED,
            "tag_x11": curses.COLOR_BLUE,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_BLUE,
        },
    ),
    Theme(
        id="catppuccin_mocha",
        name="Catppuccin Mocha",
        description="Пастельный сиреневый, сапфир и персик",
        palette_256={
            "accent": 183,
            "border": 147,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 183,
            "unselected": 111,
            "tty": 150,
            "dim": 246,
            "countdown": 216,
            "tag_x11": 150,
            "tag_wayland": 211,
            "tag_tty": 245,
            "last": 216,
            "error": 210,
            "success": 150,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="catppuccin_macchiato",
        name="Catppuccin Macchiato",
        description="Мягкий бирюзовый, розовый фламинго и нежный синий",
        palette_256={
            "accent": 116,
            "border": 111,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 111,
            "unselected": 152,
            "tty": 150,
            "dim": 246,
            "countdown": 222,
            "tag_x11": 150,
            "tag_wayland": 211,
            "tag_tty": 245,
            "last": 222,
            "error": 210,
            "success": 150,
        },
        palette_8={
            "accent": curses.COLOR_CYAN,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_CYAN,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="dracula",
        name="Dracula",
        description="Фиолетовый, неоновый розовый и ледяной голубой",
        palette_256={
            "accent": 141,
            "border": 99,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 141,
            "unselected": 117,
            "tty": 84,
            "dim": 246,
            "countdown": 228,
            "tag_x11": 84,
            "tag_wayland": 212,
            "tag_tty": 245,
            "last": 228,
            "error": 203,
            "success": 84,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_MAGENTA,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="nord",
        name="Nord",
        description="Арктический лёд, северное сияние и скандинавский синий",
        palette_256={
            "accent": 110,
            "border": 74,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 110,
            "unselected": 152,
            "tty": 108,
            "dim": 245,
            "countdown": 222,
            "tag_x11": 108,
            "tag_wayland": 139,
            "tag_tty": 245,
            "last": 222,
            "error": 167,
            "success": 108,
        },
        palette_8={
            "accent": curses.COLOR_CYAN,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_CYAN,
            "unselected": curses.COLOR_WHITE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="tokyo_night",
        name="Tokyo Night",
        description="Ночной Токио: неон-синий, пурпур и бирюза",
        palette_256={
            "accent": 111,
            "border": 68,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 111,
            "unselected": 80,
            "tty": 115,
            "dim": 245,
            "countdown": 215,
            "tag_x11": 115,
            "tag_wayland": 141,
            "tag_tty": 245,
            "last": 215,
            "error": 203,
            "success": 115,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_MAGENTA,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="one_dark",
        name="One Dark",
        description="Классика Atom/VSCode: небесный синий, шалфей и коралл",
        palette_256={
            "accent": 75,
            "border": 39,
            "greeting": 253,
            "selected_fg": 16,
            "selected_bg": 75,
            "unselected": 80,
            "tty": 114,
            "dim": 245,
            "countdown": 180,
            "tag_x11": 114,
            "tag_wayland": 176,
            "tag_tty": 245,
            "last": 180,
            "error": 204,
            "success": 114,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_CYAN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_CYAN,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_BLUE,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="monokai_pro",
        name="Monokai Pro",
        description="Яркая маджента, лайм и лимонное золото",
        palette_256={
            "accent": 197,
            "border": 148,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 221,
            "unselected": 81,
            "tty": 148,
            "dim": 245,
            "countdown": 221,
            "tag_x11": 148,
            "tag_wayland": 197,
            "tag_tty": 245,
            "last": 221,
            "error": 197,
            "success": 148,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_GREEN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_MAGENTA,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="solarized_dark",
        name="Solarized Dark",
        description="Научно-выверенный Solarized: циан, синий и охра",
        palette_256={
            "accent": 37,
            "border": 33,
            "greeting": 252,
            "selected_fg": 255,
            "selected_bg": 33,
            "unselected": 37,
            "tty": 64,
            "dim": 244,
            "countdown": 136,
            "tag_x11": 64,
            "tag_wayland": 125,
            "tag_tty": 244,
            "last": 136,
            "error": 160,
            "success": 64,
        },
        palette_8={
            "accent": curses.COLOR_CYAN,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="everforest",
        name="Everforest",
        description="Уютный хвойный лес, мох и тёплый янтарь",
        palette_256={
            "accent": 107,
            "border": 108,
            "greeting": 223,
            "selected_fg": 235,
            "selected_bg": 107,
            "unselected": 108,
            "tty": 150,
            "dim": 245,
            "countdown": 215,
            "tag_x11": 107,
            "tag_wayland": 175,
            "tag_tty": 245,
            "last": 215,
            "error": 167,
            "success": 107,
        },
        palette_8={
            "accent": curses.COLOR_GREEN,
            "border": curses.COLOR_GREEN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_GREEN,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_YELLOW,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="kanagawa",
        name="Kanagawa",
        description="Большая волна: глубокий синий, золото и сакура",
        palette_256={
            "accent": 179,
            "border": 68,
            "greeting": 223,
            "selected_fg": 255,
            "selected_bg": 68,
            "unselected": 110,
            "tty": 108,
            "dim": 245,
            "countdown": 179,
            "tag_x11": 108,
            "tag_wayland": 175,
            "tag_tty": 245,
            "last": 179,
            "error": 167,
            "success": 108,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="rose_pine",
        name="Rose Pine",
        description="Нежная роза, ирис, морская пена и золото",
        palette_256={
            "accent": 217,
            "border": 146,
            "greeting": 254,
            "selected_fg": 16,
            "selected_bg": 217,
            "unselected": 116,
            "tty": 146,
            "dim": 246,
            "countdown": 222,
            "tag_x11": 116,
            "tag_wayland": 211,
            "tag_tty": 246,
            "last": 222,
            "error": 211,
            "success": 116,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_RED,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_RED,
            "tty": curses.COLOR_MAGENTA,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_CYAN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="synthwave84",
        name="Synthwave '84",
        description="Ретровейв 80-х: горячий розовый, лазерный циан и закат",
        palette_256={
            "accent": 199,
            "border": 135,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 51,
            "unselected": 51,
            "tty": 213,
            "dim": 247,
            "countdown": 227,
            "tag_x11": 51,
            "tag_wayland": 199,
            "tag_tty": 246,
            "last": 227,
            "error": 196,
            "success": 51,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_CYAN,
            "unselected": curses.COLOR_MAGENTA,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_CYAN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="cyberpunk",
        name="Cyberpunk 2077",
        description="Найт-Сити: кислотный жёлтый, кибер-циан и неон-розовый",
        palette_256={
            "accent": 226,
            "border": 51,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 226,
            "unselected": 51,
            "tty": 201,
            "dim": 246,
            "countdown": 201,
            "tag_x11": 51,
            "tag_wayland": 201,
            "tag_tty": 245,
            "last": 226,
            "error": 196,
            "success": 51,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_CYAN,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_YELLOW,
            "tty": curses.COLOR_MAGENTA,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_MAGENTA,
            "tag_x11": curses.COLOR_CYAN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_CYAN,
        },
    ),
    Theme(
        id="matrix",
        name="Matrix",
        description="Фосфорный зелёный терминал из Матрицы",
        palette_256={
            "accent": 46,
            "border": 34,
            "greeting": 120,
            "selected_fg": 16,
            "selected_bg": 46,
            "unselected": 40,
            "tty": 35,
            "dim": 28,
            "countdown": 82,
            "tag_x11": 46,
            "tag_wayland": 118,
            "tag_tty": 28,
            "last": 154,
            "error": 196,
            "success": 46,
        },
        palette_8={
            "accent": curses.COLOR_GREEN,
            "border": curses.COLOR_GREEN,
            "greeting": curses.COLOR_GREEN,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_GREEN,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_GREEN,
            "countdown": curses.COLOR_GREEN,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_GREEN,
            "tag_tty": curses.COLOR_GREEN,
            "last": curses.COLOR_WHITE,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="oxocarbon",
        name="Oxocarbon",
        description="IBM Carbon: ультра-контрастный циан, кобальт и фуксия",
        palette_256={
            "accent": 81,
            "border": 33,
            "greeting": 255,
            "selected_fg": 255,
            "selected_bg": 205,
            "unselected": 85,
            "tty": 111,
            "dim": 246,
            "countdown": 81,
            "tag_x11": 85,
            "tag_wayland": 205,
            "tag_tty": 245,
            "last": 81,
            "error": 196,
            "success": 85,
        },
        palette_8={
            "accent": curses.COLOR_CYAN,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_GREEN,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_CYAN,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_CYAN,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="amber_crt",
        name="Amber CRT",
        description="Винтажный янтарный ЭЛТ-монитор 80-х",
        palette_256={
            "accent": 214,
            "border": 172,
            "greeting": 222,
            "selected_fg": 16,
            "selected_bg": 214,
            "unselected": 178,
            "tty": 136,
            "dim": 130,
            "countdown": 220,
            "tag_x11": 214,
            "tag_wayland": 220,
            "tag_tty": 130,
            "last": 222,
            "error": 196,
            "success": 214,
        },
        palette_8={
            "accent": curses.COLOR_YELLOW,
            "border": curses.COLOR_YELLOW,
            "greeting": curses.COLOR_YELLOW,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_YELLOW,
            "tty": curses.COLOR_YELLOW,
            "dim": curses.COLOR_YELLOW,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_YELLOW,
            "tag_wayland": curses.COLOR_WHITE,
            "tag_tty": curses.COLOR_YELLOW,
            "last": curses.COLOR_WHITE,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_YELLOW,
        },
    ),
    Theme(
        id="monochrome",
        name="Monochrome Minimal",
        description="Строгий чёрно-белый минимализм",
        palette_256={
            "accent": 255,
            "border": 248,
            "greeting": 255,
            "selected_fg": 16,
            "selected_bg": 255,
            "unselected": 250,
            "tty": 246,
            "dim": 242,
            "countdown": 255,
            "tag_x11": 252,
            "tag_wayland": 252,
            "tag_tty": 244,
            "last": 255,
            "error": 255,
            "success": 255,
        },
        palette_8={
            "accent": curses.COLOR_WHITE,
            "border": curses.COLOR_WHITE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_WHITE,
            "unselected": curses.COLOR_WHITE,
            "tty": curses.COLOR_WHITE,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_WHITE,
            "tag_x11": curses.COLOR_WHITE,
            "tag_wayland": curses.COLOR_WHITE,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_WHITE,
            "error": curses.COLOR_WHITE,
            "success": curses.COLOR_WHITE,
        },
    ),
    Theme(
        id="catppuccin_frappe",
        name="Catppuccin Frappé",
        description="Пастельный мока-латте, лаванда и розовый фламинго",
        palette_256={
            "accent": 182,
            "border": 8,
            "greeting": 189,
            "selected_fg": 237,
            "selected_bg": 182,
            "unselected": 111,
            "tty": 115,
            "dim": 109,
            "countdown": 186,
            "tag_x11": 150,
            "tag_wayland": 218,
            "tag_tty": 109,
            "last": 216,
            "error": 174,
            "success": 150,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="catppuccin_latte",
        name="Catppuccin Latte",
        description="Светлая пастель, мятный лавандовый и тёплый крем",
        window_bg_256=255,
        window_fg_256=240,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 99,
            "border": 248,
            "greeting": 240,
            "selected_fg": 255,
            "selected_bg": 99,
            "unselected": 27,
            "tty": 30,
            "dim": 243,
            "countdown": 172,
            "tag_x11": 70,
            "tag_wayland": 176,
            "tag_tty": 248,
            "last": 202,
            "error": 161,
            "success": 70,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_MAGENTA,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="tokyo_night_storm",
        name="Tokyo Night Storm",
        description="Штормовой индиго, неоновая циания и электрический синий",
        palette_256={
            "accent": 111,
            "border": 61,
            "greeting": 153,
            "selected_fg": 236,
            "selected_bg": 111,
            "unselected": 117,
            "tty": 80,
            "dim": 60,
            "countdown": 179,
            "tag_x11": 149,
            "tag_wayland": 141,
            "tag_tty": 60,
            "last": 215,
            "error": 210,
            "success": 149,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="gruvbox_dark_hard",
        name="Gruvbox Dark Hard",
        description="Тёмный пергамент, жжёный оранжевый и лесная зелень",
        palette_256={
            "accent": 208,
            "border": 59,
            "greeting": 187,
            "selected_fg": 234,
            "selected_bg": 214,
            "unselected": 108,
            "tty": 108,
            "dim": 138,
            "countdown": 214,
            "tag_x11": 142,
            "tag_wayland": 174,
            "tag_tty": 138,
            "last": 208,
            "error": 203,
            "success": 142,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_YELLOW,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_YELLOW,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="one_light",
        name="One Light",
        description="Светлая бумага Atom, кобальт и сигнальный красный",
        window_bg_256=15,
        window_fg_256=237,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 69,
            "border": 252,
            "greeting": 237,
            "selected_fg": 15,
            "selected_bg": 69,
            "unselected": 31,
            "tty": 71,
            "dim": 247,
            "countdown": 136,
            "tag_x11": 71,
            "tag_wayland": 127,
            "tag_tty": 247,
            "last": 167,
            "error": 167,
            "success": 71,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="solarized_light",
        name="Solarized Light",
        description="Тёплая слоновая кость, синий акцент и оливковая зелень",
        window_bg_256=230,
        window_fg_256=242,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 166,
            "border": 247,
            "greeting": 242,
            "selected_fg": 230,
            "selected_bg": 32,
            "unselected": 32,
            "tty": 36,
            "dim": 247,
            "countdown": 136,
            "tag_x11": 100,
            "tag_wayland": 168,
            "tag_tty": 247,
            "last": 166,
            "error": 166,
            "success": 100,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_CYAN,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="github_dark",
        name="GitHub Dark",
        description="Ночной графит, синий #58a6ff и зелёный успех",
        palette_256={
            "accent": 75,
            "border": 237,
            "greeting": 252,
            "selected_fg": 15,
            "selected_bg": 26,
            "unselected": 75,
            "tty": 246,
            "dim": 246,
            "countdown": 179,
            "tag_x11": 71,
            "tag_wayland": 141,
            "tag_tty": 246,
            "last": 179,
            "error": 203,
            "success": 71,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_WHITE,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="night_owl",
        name="Night Owl",
        description="Глубокий океан, аквамарин и тёплый янтарь",
        palette_256={
            "accent": 111,
            "border": 237,
            "greeting": 254,
            "selected_fg": 233,
            "selected_bg": 111,
            "unselected": 116,
            "tty": 149,
            "dim": 66,
            "countdown": 222,
            "tag_x11": 149,
            "tag_wayland": 176,
            "tag_tty": 66,
            "last": 209,
            "error": 203,
            "success": 149,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="palenight",
        name="Palenight",
        description="Материальный индиго, лаванда и фуксия",
        palette_256={
            "accent": 176,
            "border": 238,
            "greeting": 146,
            "selected_fg": 236,
            "selected_bg": 111,
            "unselected": 111,
            "tty": 117,
            "dim": 60,
            "countdown": 221,
            "tag_x11": 150,
            "tag_wayland": 176,
            "tag_tty": 60,
            "last": 209,
            "error": 203,
            "success": 150,
        },
        palette_8={
            "accent": curses.COLOR_MAGENTA,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="horizon",
        name="Horizon",
        description="Закатный коралл, оранжевое солнце и бирюзовый горизонт",
        palette_256={
            "accent": 168,
            "border": 236,
            "greeting": 188,
            "selected_fg": 234,
            "selected_bg": 168,
            "unselected": 75,
            "tty": 42,
            "dim": 60,
            "countdown": 216,
            "tag_x11": 42,
            "tag_wayland": 205,
            "tag_tty": 60,
            "last": 216,
            "error": 168,
            "success": 42,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_RED,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_RED,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="nightfox",
        name="Nightfox",
        description="Лисий индиго, ледяная циания и тёплое фуксия",
        palette_256={
            "accent": 74,
            "border": 237,
            "greeting": 252,
            "selected_fg": 235,
            "selected_bg": 74,
            "unselected": 80,
            "tty": 108,
            "dim": 66,
            "countdown": 180,
            "tag_x11": 108,
            "tag_wayland": 140,
            "tag_tty": 66,
            "last": 215,
            "error": 167,
            "success": 108,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLUE,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_GREEN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_YELLOW,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="rose_pine_dawn",
        name="Rosé Pine Dawn",
        description="Утренняя роза, золото и сосновый туман",
        window_bg_256=255,
        window_fg_256=60,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 174,
            "border": 252,
            "greeting": 60,
            "selected_fg": 255,
            "selected_bg": 174,
            "unselected": 66,
            "tty": 67,
            "dim": 247,
            "countdown": 179,
            "tag_x11": 66,
            "tag_wayland": 103,
            "tag_tty": 247,
            "last": 132,
            "error": 132,
            "success": 66,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_MAGENTA,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_RED,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_BLUE,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_BLUE,
        },
    ),
    Theme(
        id="kanagawa_dragon",
        name="Kanagawa Dragon",
        description="Драконовья роща, кроваво-красная охра и волна индиго",
        palette_256={
            "accent": 167,
            "border": 237,
            "greeting": 251,
            "selected_fg": 233,
            "selected_bg": 66,
            "unselected": 109,
            "tty": 247,
            "dim": 243,
            "countdown": 180,
            "tag_x11": 108,
            "tag_wayland": 140,
            "tag_tty": 247,
            "last": 167,
            "error": 167,
            "success": 108,
        },
        palette_8={
            "accent": curses.COLOR_RED,
            "border": curses.COLOR_YELLOW,
            "greeting": curses.COLOR_WHITE,
            "selected_fg": curses.COLOR_BLACK,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_CYAN,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_WHITE,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_WHITE,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
    Theme(
        id="modus_operandi",
        name="Modus Operandi",
        description="Высокая контрастность: чистый чёрный на белом",
        window_bg_256=15,
        window_fg_256=0,
        window_bg_8=curses.COLOR_WHITE,
        window_fg_8=curses.COLOR_BLACK,
        palette_256={
            "accent": 12,
            "border": 236,
            "greeting": 0,
            "selected_fg": 15,
            "selected_bg": 12,
            "unselected": 20,
            "tty": 23,
            "dim": 238,
            "countdown": 94,
            "tag_x11": 22,
            "tag_wayland": 127,
            "tag_tty": 238,
            "last": 160,
            "error": 160,
            "success": 22,
        },
        palette_8={
            "accent": curses.COLOR_BLUE,
            "border": curses.COLOR_BLACK,
            "greeting": curses.COLOR_BLACK,
            "selected_fg": curses.COLOR_WHITE,
            "selected_bg": curses.COLOR_BLUE,
            "unselected": curses.COLOR_BLUE,
            "tty": curses.COLOR_CYAN,
            "dim": curses.COLOR_BLACK,
            "countdown": curses.COLOR_YELLOW,
            "tag_x11": curses.COLOR_GREEN,
            "tag_wayland": curses.COLOR_MAGENTA,
            "tag_tty": curses.COLOR_BLACK,
            "last": curses.COLOR_RED,
            "error": curses.COLOR_RED,
            "success": curses.COLOR_GREEN,
        },
    ),
]

THEMES: dict[str, Theme] = {theme.id: theme for theme in _THEMES_LIST}
THEME_ORDER: list[str] = [theme.id for theme in _THEMES_LIST]


# ─── Светлые / тёмные темы и семейства ─────────────────
# Светлые темы — это темы с явно заданным светлым фоном окна (window_bg_256).
LIGHT_THEME_IDS: tuple[str, ...] = tuple(
    tid for tid in THEME_ORDER if THEMES[tid].window_bg_256 >= 0
)
DARK_THEME_IDS: tuple[str, ...] = tuple(
    tid for tid in THEME_ORDER if THEMES[tid].window_bg_256 < 0
)

# Семейства тем (id семейства → список тем). Только семейства из 2+ тем:
# «случайная семейства» имеет смысл, когда есть из чего выбирать.
THEME_FAMILIES: dict[str, tuple[str, ...]] = {
    "ayu": ("ayu_dark", "ayu_mirage", "ayu_light"),
    "gruvbox": ("gruvbox_dark", "gruvbox_material", "gruvbox_dark_hard", "gruvbox_light"),
    "catppuccin": ("catppuccin_mocha", "catppuccin_macchiato", "catppuccin_frappe", "catppuccin_latte"),
    "tokyo_night": ("tokyo_night", "tokyo_night_storm"),
    "one": ("one_dark", "one_light"),
    "solarized": ("solarized_dark", "solarized_light"),
    "kanagawa": ("kanagawa", "kanagawa_dragon"),
    "rose_pine": ("rose_pine", "rose_pine_dawn"),
}

THEME_FAMILY_NAMES: dict[str, str] = {
    "ayu": "Ayu",
    "gruvbox": "Gruvbox",
    "catppuccin": "Catppuccin",
    "tokyo_night": "Tokyo Night",
    "one": "One",
    "solarized": "Solarized",
    "kanagawa": "Kanagawa",
    "rose_pine": "Rosé Pine",
}


def is_light_theme(theme_id: str) -> bool:
    """True, если тема светлая (имеет светлый фон окна)."""
    return theme_id in LIGHT_THEME_IDS


# ─── Спецификации тем (конкретная тема, «случайная» или тема приложения) ─
# Спецификация (spec) — строка, которую можно сохранить в настройках/расписании:
#   ""                          — не задана (в расписании: оставить тему предыдущего часа)
#   "app_theme"                 — в расписании: использовать установленную тему приложения
#   "<theme_id>"                — конкретная тема, напр. "catppuccin_mocha"
#   "random"                    — случайная из всех (нескрытых) тем
#   "random_light"              — случайная только из светлых
#   "random_dark"               — случайная только из тёмных
#   "random_family:<fam>"       — случайная из семейства (напр. catppuccin)
#   "random_family_light:<fam>" — случайная светлая из семейства
#   "random_family_dark:<fam>"  — случайная тёмная из семейства
APP_THEME_SPEC = "app_theme"
RANDOM_ANY = "random"
RANDOM_LIGHT = "random_light"
RANDOM_DARK = "random_dark"
_FAMILY_PREFIX = "random_family:"
_FAMILY_LIGHT_PREFIX = "random_family_light:"
_FAMILY_DARK_PREFIX = "random_family_dark:"

# ─── Правила скрытия тем (hidden_themes) ───────────────
# В списке hidden_themes можно комбинировать групповые фильтры и конкретные ID:
#   "hide_light"                 — скрыть все светлые темы
#   "hide_dark"                  — скрыть все тёмные темы
#   "hide_random"                — скрыть пункты «Случайная...» из выбора тем
#   "hide_family:<fam>"          — скрыть всё семейство
#   "hide_family_light:<fam>"    — скрыть светлые темы семейства
#   "hide_family_dark:<fam>"     — скрыть тёмные темы семейства
#   "<theme_id>"                 — скрыть конкретную тему
HIDE_LIGHT = "hide_light"
HIDE_DARK = "hide_dark"
HIDE_RANDOM = "hide_random"
_HIDE_FAMILY_PREFIX = "hide_family:"
_HIDE_FAMILY_LIGHT_PREFIX = "hide_family_light:"
_HIDE_FAMILY_DARK_PREFIX = "hide_family_dark:"


def _family_pool(family: str, variant: str) -> list[str]:
    """Список тем семейства для варианта any/light/dark (может быть пустым)."""
    members = THEME_FAMILIES.get(family, ())
    if variant == "light":
        return [tid for tid in members if tid in LIGHT_THEME_IDS]
    if variant == "dark":
        return [tid for tid in members if tid in DARK_THEME_IDS]
    return list(members)


def is_valid_hidden_theme_rule(rule: str) -> bool:
    """True, если строка является корректным правилом скрытия тем."""
    if not isinstance(rule, str) or not rule:
        return False
    if rule in (HIDE_LIGHT, HIDE_DARK, HIDE_RANDOM):
        return True
    if rule in THEMES:
        return True
    for prefix, variant in (
        (_HIDE_FAMILY_LIGHT_PREFIX, "light"),
        (_HIDE_FAMILY_DARK_PREFIX, "dark"),
        (_HIDE_FAMILY_PREFIX, "any"),
    ):
        if rule.startswith(prefix):
            fam = rule[len(prefix):]
            return len(_family_pool(fam, variant)) > 0
    return False


def expand_hidden_theme_rule(rule: str) -> set[str]:
    """Возвращает множество конкретных theme_id, скрываемых одним правилом."""
    if rule == HIDE_LIGHT:
        return set(LIGHT_THEME_IDS)
    if rule == HIDE_DARK:
        return set(DARK_THEME_IDS)
    if rule == HIDE_RANDOM:
        return set()
    if rule in THEMES:
        return {rule}
    for prefix, variant in (
        (_HIDE_FAMILY_LIGHT_PREFIX, "light"),
        (_HIDE_FAMILY_DARK_PREFIX, "dark"),
        (_HIDE_FAMILY_PREFIX, "any"),
    ):
        if rule.startswith(prefix):
            return set(_family_pool(rule[len(prefix):], variant))
    return set()


def resolve_hidden_theme_ids(hidden_rules: Iterable[str] | None) -> set[str]:
    """Объединяет все правила скрытия в множество скрытых конкретных theme_id."""
    if not hidden_rules:
        return set()
    hidden: set[str] = set()
    for rule in hidden_rules:
        if isinstance(rule, str):
            hidden.update(expand_hidden_theme_rule(rule))
    return hidden


def get_visible_theme_ids(hidden_rules: Iterable[str] | None = None) -> list[str]:
    """
    Возвращает список видимых (не скрытых) конкретных theme_id в каталожном порядке.
    Если скрыты вообще все темы (напр., из повреждённого JSON) — возвращает весь каталог.
    """
    hidden = resolve_hidden_theme_ids(hidden_rules)
    if not hidden or len(hidden) >= len(THEME_ORDER):
        return list(THEME_ORDER)
    return [tid for tid in THEME_ORDER if tid not in hidden]


def are_random_themes_hidden(hidden_rules: Iterable[str] | None = None) -> bool:
    """True, если пользователь скрыл пункты случайных тем в выборе тем."""
    return bool(hidden_rules and HIDE_RANDOM in hidden_rules)


def is_rule_covered_by_others(rule: str, active_rules: set[str]) -> bool:
    """
    True, если правило не отмечено напрямую, но все его конкретные темы
    уже скрыты другими активными правилами (для подсказки «Через фильтр»).
    """
    if rule in active_rules or rule == HIDE_RANDOM:
        return False
    target = expand_hidden_theme_rule(rule)
    if not target:
        return False
    other_hidden = resolve_hidden_theme_ids(active_rules)
    return target.issubset(other_hidden)


# Английские описания всех 39 тем (для переключения языка на English).
_THEME_DESCRIPTIONS_EN: dict[str, str] = {
    "botyaradm_classic": "Signature sky cyan and deep blue",
    "pacman": "Arch Blue (#1793D1) and Pacman yellow",
    "ayu_dark": "Golden amber, turquoise and warm cream",
    "ayu_mirage": "Soft amber, mint and deep sea blue",
    "ayu_light": "Light paper, amber accent and cobalt",
    "gruvbox_dark": "Warm retro orange, mustard and aqua",
    "gruvbox_material": "Calm terracotta, sage and warm sand",
    "gruvbox_light": "Light parchment, ochre and forest green",
    "catppuccin_mocha": "Pastel mauve, sapphire and warm peach",
    "catppuccin_macchiato": "Soft teal, flamingo pink and gentle blue",
    "dracula": "Purple, neon pink and icy cyan",
    "nord": "Arctic ice, aurora and Nordic blue",
    "tokyo_night": "Tokyo night: neon blue, purple and cyan",
    "one_dark": "Atom/VSCode classic: sky blue, sage and coral",
    "monokai_pro": "Vibrant magenta, lime and lemon gold",
    "solarized_dark": "Precision Solarized: cyan, blue and ochre",
    "everforest": "Cozy pine forest, moss and warm amber",
    "kanagawa": "Great Wave: deep navy, gold and sakura",
    "rose_pine": "Soft rose, iris, foam and muted gold",
    "synthwave84": "80s retrowave: hot pink, laser cyan and sunset",
    "cyberpunk": "Night City: acid yellow, cyber cyan and neon pink",
    "matrix": "Phosphor green terminal from The Matrix",
    "oxocarbon": "IBM Carbon: ultra-contrast cyan, cobalt and fuchsia",
    "amber_crt": "Vintage 80s amber CRT monitor",
    "monochrome": "Crisp black-and-white minimalism",
    "catppuccin_frappe": "Pastel mocha-latte, lavender and flamingo pink",
    "catppuccin_latte": "Light pastel, mint lavender and warm cream",
    "tokyo_night_storm": "Stormy indigo, neon cyan and electric blue",
    "gruvbox_dark_hard": "Dark parchment, burnt orange and forest green",
    "one_light": "Atom light paper, cobalt and signal red",
    "solarized_light": "Warm ivory, blue accent and olive green",
    "github_dark": "Night graphite, #58a6ff blue and success green",
    "night_owl": "Deep ocean, aquamarine and warm amber",
    "palenight": "Material indigo, lavender and fuchsia",
    "horizon": "Sunset coral, warm orange sun and turquoise horizon",
    "nightfox": "Fox indigo, icy cyan and warm fuchsia",
    "rose_pine_dawn": "Morning rose, gold and pine mist",
    "kanagawa_dragon": "Dragon grove, crimson ochre and indigo wave",
    "modus_operandi": "High contrast: pure black on crisp white",
}


def get_theme_description(theme_id: str, lang: str | None = None) -> str:
    """Возвращает локализованное описание темы."""
    active = lang if lang in ("ru", "en") else get_language()
    if active == "en" and theme_id in _THEME_DESCRIPTIONS_EN:
        return _THEME_DESCRIPTIONS_EN[theme_id]
    theme = THEMES.get(theme_id)
    return theme.description if theme else ""


def build_hidden_theme_options() -> list[tuple[str, str, str]]:
    """
    Список пунктов для экрана «Скрывать темы»: (rule_id, название, описание).
    Сначала групповые фильтры (как у случайных тем), затем все конкретные темы.
    """
    options: list[tuple[str, str, str]] = [
        (HIDE_LIGHT, tr("th_hide_light"), tr("th_hide_light_desc", count=len(LIGHT_THEME_IDS))),
        (HIDE_DARK, tr("th_hide_dark"), tr("th_hide_dark_desc", count=len(DARK_THEME_IDS))),
        (HIDE_RANDOM, tr("th_hide_random"), tr("th_hide_random_desc")),
    ]
    for family, members in THEME_FAMILIES.items():
        fname = THEME_FAMILY_NAMES.get(family, family)
        options.append((
            _HIDE_FAMILY_PREFIX + family,
            tr("th_hide_family", family=fname),
            tr("th_hide_family_desc", count=len(members), family=fname),
        ))
        light = _family_pool(family, "light")
        if light:
            options.append((
                _HIDE_FAMILY_LIGHT_PREFIX + family,
                tr("th_hide_family_light", family=fname),
                tr("th_hide_family_light_desc", family=fname, count=len(light)),
            ))
        dark = _family_pool(family, "dark")
        if dark:
            options.append((
                _HIDE_FAMILY_DARK_PREFIX + family,
                tr("th_hide_family_dark", family=fname),
                tr("th_hide_family_dark_desc", family=fname, count=len(dark)),
            ))
    for tid in THEME_ORDER:
        theme = THEMES[tid]
        tone = tr("th_tone_light") if is_light_theme(tid) else tr("th_tone_dark")
        options.append((tid, theme.name, f"{tone} · {get_theme_description(tid)}"))
    return options


def format_hidden_themes_summary(hidden_rules: Iterable[str] | None) -> str:
    """Короткая сводка скрытых тем для строки в меню настроек."""
    rules = list(hidden_rules) if hidden_rules else []
    if not rules:
        return tr("all_shown")
    hidden_count = len(resolve_hidden_theme_ids(rules))
    hide_rand = are_random_themes_hidden(rules)
    if hidden_count > 0 and hide_rand:
        return tr("hidden_n_plus_rand", n=hidden_count)
    if hide_rand:
        return tr("hidden_rand_only")
    if hidden_count > 0:
        return tr("hidden_n_of_m", n=hidden_count, m=len(THEME_ORDER))
    return tr("all_shown")


def random_spec_pool(
    spec: str,
    hidden_themes: Iterable[str] | None = None,
) -> list[str] | None:
    """
    Возвращает список тем-кандидатов для случайной спецификации.
    Если spec — не случайная спецификация, возвращает None.
    Для неизвестного семейства возвращает пустой список.
    Учитывает hidden_themes (исключает скрытые темы из пула).
    """
    base_pool: list[str] | None = None
    if spec == RANDOM_ANY:
        base_pool = list(THEME_ORDER)
    elif spec == RANDOM_LIGHT:
        base_pool = list(LIGHT_THEME_IDS)
    elif spec == RANDOM_DARK:
        base_pool = list(DARK_THEME_IDS)
    else:
        for prefix, variant in (
            (_FAMILY_LIGHT_PREFIX, "light"),
            (_FAMILY_DARK_PREFIX, "dark"),
            (_FAMILY_PREFIX, "any"),
        ):
            if spec.startswith(prefix):
                base_pool = _family_pool(spec[len(prefix):], variant)
                break
    if base_pool is None:
        return None
    if hidden_themes:
        hidden_ids = resolve_hidden_theme_ids(hidden_themes)
        if hidden_ids and len(hidden_ids) < len(THEME_ORDER):
            return [tid for tid in base_pool if tid not in hidden_ids]
    return base_pool


def is_valid_theme_spec(spec: str) -> bool:
    """True для конкретной темы или корректной случайной спецификации."""
    if not isinstance(spec, str) or not spec:
        return False
    if spec in THEMES:
        return True
    pool = random_spec_pool(spec)
    return pool is not None and len(pool) > 0


def is_valid_schedule_spec(spec: str) -> bool:
    """True для корректной спецификации часа в расписании тем (включая app_theme)."""
    return spec == APP_THEME_SPEC or is_valid_theme_spec(spec)


def theme_spec_name(spec: str) -> str:
    """Короткое отображаемое имя спецификации темы (для строк меню)."""
    if not spec:
        return tr("th_spec_unset")
    if spec == APP_THEME_SPEC:
        return tr("th_spec_app")
    if spec in THEMES:
        return THEMES[spec].name
    if spec == RANDOM_ANY:
        return tr("th_spec_random")
    if spec == RANDOM_LIGHT:
        return tr("th_spec_random_light")
    if spec == RANDOM_DARK:
        return tr("th_spec_random_dark")
    for prefix, key in (
        (_FAMILY_LIGHT_PREFIX, "th_spec_random_family_light"),
        (_FAMILY_DARK_PREFIX, "th_spec_random_family_dark"),
        (_FAMILY_PREFIX, "th_spec_random_family"),
    ):
        if spec.startswith(prefix):
            fam = spec[len(prefix):]
            return tr(key, family=THEME_FAMILY_NAMES.get(fam, fam))
    return spec


def build_random_theme_options(
    hidden_themes: Iterable[str] | None = None,
) -> list[tuple[str, str, str]]:
    """
    Список случайных спецификаций для меню выбора: (spec, имя, описание).
    Учитывает hidden_themes: пустые пулы пропускаются, а при правиле
    hide_random возвращается пустой список.
    """
    if are_random_themes_hidden(hidden_themes):
        return []

    options: list[tuple[str, str, str]] = []

    any_pool = random_spec_pool(RANDOM_ANY, hidden_themes) or []
    if any_pool:
        options.append((
            RANDOM_ANY,
            tr("th_spec_random"),
            tr("th_spec_random_desc", count=len(any_pool)),
        ))

    light_pool = random_spec_pool(RANDOM_LIGHT, hidden_themes) or []
    if light_pool:
        options.append((
            RANDOM_LIGHT,
            tr("th_spec_random_light_opt"),
            tr("th_spec_random_light_desc", count=len(light_pool)),
        ))

    dark_pool = random_spec_pool(RANDOM_DARK, hidden_themes) or []
    if dark_pool:
        options.append((
            RANDOM_DARK,
            tr("th_spec_random_dark_opt"),
            tr("th_spec_random_dark_desc", count=len(dark_pool)),
        ))

    for family in THEME_FAMILIES:
        fname = THEME_FAMILY_NAMES.get(family, family)
        fam_pool = random_spec_pool(_FAMILY_PREFIX + family, hidden_themes) or []
        if fam_pool:
            options.append((
                _FAMILY_PREFIX + family,
                tr("th_spec_random_family", family=fname),
                tr("th_spec_random_family_desc", count=len(fam_pool), family=fname),
            ))
        light = random_spec_pool(_FAMILY_LIGHT_PREFIX + family, hidden_themes) or []
        if light:
            options.append((
                _FAMILY_LIGHT_PREFIX + family,
                tr("th_spec_random_family_light", family=fname),
                tr("th_spec_random_family_light_desc", family=fname, count=len(light)),
            ))
        dark = random_spec_pool(_FAMILY_DARK_PREFIX + family, hidden_themes) or []
        if dark:
            options.append((
                _FAMILY_DARK_PREFIX + family,
                tr("th_spec_random_family_dark", family=fname),
                tr("th_spec_random_family_dark_desc", family=fname, count=len(dark)),
            ))
    return options


# ─── Подписи тем: «тема приложения» + «тема по времени» ──────────────────────
# В строке настроек «Тема оформления» показываем обе темы сразу:
#   Gruvbox Dark (Tokyo Night Storm)
# где в скобках — тема, которую в данный момент подставляет расписание.
# Если расписание выключено (или на текущий час назначена «Установленная тема
# в приложении»), показываем только тему приложения.

def _spec_display_name(spec: str, now: datetime | None, hidden_themes: Iterable[str] | None) -> str:
    """Человеческое имя спецификации: у случайных режимов — что реально выпало."""
    if spec in THEMES:
        return THEMES[spec].name
    if random_spec_pool(spec) is not None:
        return THEMES[resolve_theme_spec(spec, now, hidden_themes=hidden_themes)].name
    return theme_spec_name(spec)


def get_theme_schedule_state(
    settings: dict,
    now: datetime | None = None,
) -> tuple[str, str | None]:
    """
    Возвращает (тема приложения, тема по времени).

    Второй элемент — None, если расписание выключено или на текущий час
    назначена «Установленная тема в приложении» (тогда фактическая тема —
    ровно тема приложения). Иначе это тема, которую подставляет расписание.
    Обе позиции — готовые человеческие имена (случайные режимы раскрыты в
    конкретную тему, как она выглядит сейчас).
    """
    now = now if now is not None else datetime.now()
    hidden_themes = settings.get("hidden_themes")
    base_spec = str(settings.get("theme") or "botyaradm_classic")
    base_id = _spec_display_name(base_spec, now, hidden_themes)
    scheduled = get_scheduled_theme_id(settings, now)
    if not scheduled:
        return base_id, None
    return base_id, _spec_display_name(scheduled, now, hidden_themes)


def theme_display_name(
    settings: dict,
    now: datetime | None = None,
) -> str:
    """
    Полная подпись текущей темы для меню настроек.

    Пример: «Gruvbox Dark (Tokyo Night Storm)» — Gruvbox Dark выбрана в
    настройках приложения, а Tokyo Night Storm сейчас подставляет расписание.
    Если обе темы совпадают или расписание не влияет — только одно имя.
    """
    base_name, scheduled_name = get_theme_schedule_state(settings, now)
    if not scheduled_name or scheduled_name == base_name:
        return base_name
    return tr("opt_theme_with_schedule", base=base_name, scheduled=scheduled_name)


def resolve_theme_spec(
    spec: str,
    now: datetime | None = None,
    hidden_themes: Iterable[str] | None = None,
) -> str:
    """
    Разрешает спецификацию в конкретный theme_id.

    Случайные спецификации выбирают тему детерминированно по сиду
    «текущая дата + час + спецификация»: в течение часа тема стабильна
    (меню перерисовывается каждую секунду), а с новым часом/днём меняется.
    Если скрытые темы опустошили пул случайной спецификации — выбирает из
    оставшихся видимых тем.
    """
    if spec in THEMES:
        return spec
    if random_spec_pool(spec) is not None:
        pool = random_spec_pool(spec, hidden_themes) or []
        if not pool:
            pool = get_visible_theme_ids(hidden_themes)
        now = now if now is not None else datetime.now()
        seed = f"{now:%Y-%m-%d}|{now.hour}|{spec}"
        return random.Random(seed).choice(sorted(pool))
    visible = get_visible_theme_ids(hidden_themes)
    if "botyaradm_classic" in visible:
        return "botyaradm_classic"
    return visible[0]


def resolve_schedule_for_hour(
    schedule: dict,
    hour: int,
    now: datetime | None = None,
    fallback: str | None = None,
    hidden_themes: Iterable[str] | None = None,
) -> str | None:
    """
    Разрешает тему для часа `hour` по расписанию с наследованием.

    Час без назначения («Без изменений») берёт тему ближайшего предыдущего
    назначенного часа (по кругу через полночь: 0 → 23 → 22 → …).
    Спецификация APP_THEME_SPEC («Установленная тема в приложении») прерывает
    наследование и возвращает fallback (основную тему приложения).
    Случайная тема разрешается с привязкой к часу назначения, поэтому
    унаследованный час показывает ровно ту же тему, что и исходный час.

    fallback — тема, если ни один час не назначен или задана тема приложения.
    """
    now = now if now is not None else datetime.now()
    if isinstance(schedule, dict) and schedule:
        for offset in range(24):
            h = (hour - offset) % 24
            spec = schedule.get(str(h))
            if spec == APP_THEME_SPEC:
                return fallback
            if spec and isinstance(spec, str) and is_valid_theme_spec(spec):
                anchor = now.replace(hour=h, minute=0, second=0, microsecond=0)
                return resolve_theme_spec(spec, anchor, hidden_themes=hidden_themes)
    return fallback


def get_scheduled_theme_id(
    settings: dict,
    now: datetime | None = None,
) -> str | None:
    """
    Возвращает theme_id из расписания для текущего часа (с наследованием
    от предыдущего назначенного часа). None — если расписание выключено,
    ни один час не назначен, или для часа выбрана «Установленная тема в приложении».
    """
    if not settings.get("theme_schedule_enabled", False):
        return None
    schedule = settings.get("theme_schedule") or {}
    if not isinstance(schedule, dict):
        return None
    now = now if now is not None else datetime.now()
    hidden_themes = settings.get("hidden_themes")
    return resolve_schedule_for_hour(
        schedule,
        now.hour,
        now,
        fallback=None,
        hidden_themes=hidden_themes,
    )


def effective_theme_id(settings: dict, now: datetime | None = None) -> str:
    """
    Итоговая тема интерфейса: тема из расписания для текущего часа,
    либо основная тема из настроек (тоже разрешается, если она случайная).
    """
    hidden_themes = settings.get("hidden_themes")
    scheduled = get_scheduled_theme_id(settings, now)
    if scheduled:
        return scheduled
    base = str(settings.get("theme") or "botyaradm_classic")
    return resolve_theme_spec(base, now, hidden_themes=hidden_themes)


def build_theme_picker_options(
    include_unset: bool = False,
    include_app_theme: bool = False,
    hidden_themes: Iterable[str] | None = None,
    app_theme_spec: str | None = None,
) -> list[tuple[str, str, str]]:
    """
    Единый список пунктов для выбора темы: (spec, имя, описание).

    Если include_unset=True — первым пунктом добавляет «Без изменений».
    Если include_app_theme=True — сразу после него добавляет
    «Установленная тема в приложении».
    Далее идут случайные режимы (если не скрыты) и видимые конкретные темы.
    """
    options: list[tuple[str, str, str]] = []
    if include_unset:
        options.append(("", tr("th_spec_unset"), tr("th_spec_unset_desc")))
    if include_app_theme:
        app_desc = (
            tr("th_spec_app_desc_named", name=theme_spec_name(app_theme_spec))
            if app_theme_spec
            else tr("th_spec_app_desc")
        )
        options.append((
            APP_THEME_SPEC,
            tr("th_spec_app_full"),
            app_desc,
        ))
    options += build_random_theme_options(hidden_themes)
    visible_ids = get_visible_theme_ids(hidden_themes)
    options += [
        (tid, THEMES[tid].name, get_theme_description(tid)) for tid in visible_ids
    ]
    return options


# Готовые пресеты расписания тем: (название, описание, словарь {час: spec})
THEME_SCHEDULE_PRESETS: list[tuple[str, str, dict[str, str]]] = [
    (
        "День светлый · Ночь тема приложения",
        "08:00 случайная светлая · 20:00 тема приложения",
        {"8": RANDOM_LIGHT, "20": APP_THEME_SPEC},
    ),
    (
        "День / Ночь (случайные)",
        "08:00 случайная светлая · 20:00 случайная тёмная",
        {"8": RANDOM_LIGHT, "20": RANDOM_DARK},
    ),
    (
        "Catppuccin: День / Ночь",
        "08:00 Catppuccin Latte · 20:00 Catppuccin Mocha",
        {"8": "catppuccin_latte", "20": "catppuccin_mocha"},
    ),
    (
        "Gruvbox: День / Ночь",
        "08:00 Gruvbox Light · 20:00 Gruvbox Dark",
        {"8": "gruvbox_light", "20": "gruvbox_dark"},
    ),
    (
        "Ayu: Утро / Вечер / Ночь",
        "07:00 Light · 17:00 Mirage · 21:00 Dark",
        {"7": "ayu_light", "17": "ayu_mirage", "21": "ayu_dark"},
    ),
    (
        "Случайная тема каждый час",
        "Новая случайная тема каждые 60 минут",
        {str(h): RANDOM_ANY for h in range(24)},
    ),
]


def get_theme_schedule_presets(
    lang: str | None = None,
) -> list[tuple[str, str, dict[str, str]]]:
    """Возвращает локализованные готовые пресеты расписания тем."""
    return [
        (
            tr("preset_day_app_name", lang=lang),
            tr("preset_day_app_desc", lang=lang),
            {"8": RANDOM_LIGHT, "20": APP_THEME_SPEC},
        ),
        (
            tr("preset_day_night_rand_name", lang=lang),
            tr("preset_day_night_rand_desc", lang=lang),
            {"8": RANDOM_LIGHT, "20": RANDOM_DARK},
        ),
        (
            tr("preset_catppuccin_name", lang=lang),
            tr("preset_catppuccin_desc", lang=lang),
            {"8": "catppuccin_latte", "20": "catppuccin_mocha"},
        ),
        (
            tr("preset_gruvbox_name", lang=lang),
            tr("preset_gruvbox_desc", lang=lang),
            {"8": "gruvbox_light", "20": "gruvbox_dark"},
        ),
        (
            tr("preset_ayu_name", lang=lang),
            tr("preset_ayu_desc", lang=lang),
            {"7": "ayu_light", "17": "ayu_mirage", "21": "ayu_dark"},
        ),
        (
            tr("preset_hourly_name", lang=lang),
            tr("preset_hourly_desc", lang=lang),
            {str(h): RANDOM_ANY for h in range(24)},
        ),
    ]


def _x256_to_rgb(color: int) -> tuple[int, int, int]:
    """Конвертирует индекс 256-цветной палитры xterm (0..255) в (R, G, B)."""
    if color < 0:
        return (0, 0, 0)
    if color < 16:
        return _ANSI_16_RGB[color]
    if color <= 231:
        idx = color - 16
        r = _CUBE_LEVELS[idx // 36]
        g = _CUBE_LEVELS[(idx // 6) % 6]
        b = _CUBE_LEVELS[idx % 6]
        return (r, g, b)
    gray = 8 + (color - 232) * 10
    return (gray, gray, gray)


def _build_linux_vt_palette(theme: Theme) -> list[tuple[int, int, int]]:
    """
    Строит 16-цветную 24-битную RGB-палитру Linux VT (слоты 0..15) для темы.

    Слоты 0..7 доступны как для текста, так и для фона; слоты 8..15 активируются
    в Linux VT флагом A_BOLD на цвете текста 0..7. Это позволяет задать точный
    RGB-цвет для каждого элемента интерфейса (фон окна, выделенная строка,
    невыделенные пункты, описания, рамки, логотип, теги и т.д.).
    """
    p = theme.palette_256
    win_bg = (
        _x256_to_rgb(theme.window_bg_256)
        if theme.window_bg_256 >= 0
        else (0, 0, 0)
    )
    return [
        win_bg,                           # 0: COLOR_BLACK   -> фон окна
        _x256_to_rgb(p["error"]),         # 1: COLOR_RED     -> ошибка
        _x256_to_rgb(p["tag_x11"]),       # 2: COLOR_GREEN   -> [X11]
        _x256_to_rgb(p["tag_tty"]),       # 3: COLOR_YELLOW  -> [TTY]
        _x256_to_rgb(p["selected_bg"]),   # 4: COLOR_BLUE    -> фон выбранной строки
        _x256_to_rgb(p["tag_wayland"]),   # 5: COLOR_MAGENTA -> [Wayland]
        _x256_to_rgb(p["unselected"]),    # 6: COLOR_CYAN    -> невыделенные пункты
        _x256_to_rgb(p["dim"]),           # 7: COLOR_WHITE   -> описания / подсказки
        _x256_to_rgb(p["selected_fg"]),   # 8: BLACK  | BOLD -> текст выбранной строки
        _x256_to_rgb(p["last"]),          # 9: RED    | BOLD -> маркер *last
        _x256_to_rgb(p["tty"]),           # a: GREEN  | BOLD -> пункт TTY
        _x256_to_rgb(p["countdown"]),     # b: YELLOW | BOLD -> таймер автозапуска
        _x256_to_rgb(p["border"]),        # c: BLUE   | BOLD -> рамки
        _x256_to_rgb(p["accent"]),        # d: MAG    | BOLD -> акцент / логотип
        _x256_to_rgb(p["success"]),       # e: CYAN   | BOLD -> успех
        _x256_to_rgb(p["greeting"]),      # f: WHITE  | BOLD -> приветствие / заголовки
    ]


def _is_linux_vt() -> bool:
    """
    Возвращает True, если stdout подключён к настоящей виртуальной консоли
    Linux (/dev/tty1..63, TERM=linux), поддерживающей ESC ] P / ESC ] R.
    """
    term = os.environ.get("TERM", "")
    if not (term == "linux" or term.startswith("linux-")):
        return False

    override = os.environ.get("BOTYARADM_TTY_PALETTE")
    if override is not None:
        return override.strip().lower() in ("1", "true", "yes", "on")

    try:
        fd = sys.stdout.fileno()
        if not os.isatty(fd):
            return False
    except (AttributeError, OSError, ValueError):
        return False

    # Основная проверка: ioctl KDGETMODE работает только на реальном Linux VT
    try:
        import array
        import fcntl

        buf = array.array("i", [0])
        fcntl.ioctl(fd, _KDGETMODE, buf, True)
        if buf[0] in _KD_TEXT_MODES:
            return True
    except (ImportError, OSError, ValueError):
        pass

    # Запасная проверка по имени устройства (/dev/ttyN или /dev/vc/N)
    try:
        tty_name = os.ttyname(fd)
        if tty_name.startswith("/dev/tty") and tty_name[8:].isdigit():
            return True
        if tty_name.startswith("/dev/vc/") and tty_name[8:].isdigit():
            return True
    except OSError:
        pass

    return False


def _write_tty_bytes(data: bytes) -> bool:
    """Надёжно записывает escape-последовательность напрямую в TTY."""
    try:
        fd = sys.stdout.fileno()
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                return False
            view = view[written:]
        return True
    except (AttributeError, OSError, ValueError):
        return False


def _apply_linux_vt_palette(theme: Theme) -> bool:
    """Применяет 16-цветную RGB-палитру темы к текущей виртуальной консоли Linux."""
    global _tty_palette_active
    palette = _build_linux_vt_palette(theme)
    payload = b"".join(
        f"\x1b]P{idx:x}{r:02x}{g:02x}{b:02x}".encode("ascii")
        for idx, (r, g, b) in enumerate(palette)
    )
    if _write_tty_bytes(payload):
        _tty_palette_active = True
        return True
    return False


def reset_tty_palette() -> None:
    """Восстанавливает стандартную палитру Linux TTY (ESC ] R), если она менялась."""
    global _tty_palette_active
    if not _tty_palette_active:
        return
    _tty_palette_active = False
    _write_tty_bytes(b"\x1b]R")


atexit.register(reset_tty_palette)


def get_theme(theme_id: str | None) -> Theme:
    """
    Возвращает тему по ID или тему по умолчанию.

    Если передана случайная спецификация (напр. "random" или
    "random_family:catppuccin"), разрешает её в конкретную тему на текущий
    час — это позволяет использовать случайные темы как основную тему.
    """
    if theme_id and theme_id in THEMES:
        return THEMES[theme_id]
    if theme_id and random_spec_pool(theme_id) is not None:
        return THEMES[resolve_theme_spec(theme_id)]
    return THEMES["botyaradm_classic"]


def init_theme_colors(
    theme_id: str | None,
    stdscr: "curses.window | None" = None,
) -> dict[str, int]:
    """
    Инициализирует цветовые пары curses согласно выбранной теме.

    Поддерживает три режима:
      1. 256-цветные терминалы (xterm-256color, alacritty, kitty, foot и др.)
      2. Настоящий Linux TTY (/dev/tty1..63, TERM=linux): точная 16-цветная
         24-битная RGB-палитра через ESC ] P (все элементы, включая селекторы)
      3. Улучшенный 8-цветный fallback для остальных терминалов (плюс монохром)
    """
    attrs = {
        "greeting": curses.A_BOLD,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "unselected": curses.A_NORMAL,
        "tty": curses.A_NORMAL,
        "accent": curses.A_BOLD,
        "border": curses.A_NORMAL,
        "dim": curses.A_DIM,
        "countdown": curses.A_BOLD,
        "tag_x11": curses.A_BOLD,
        "tag_wayland": curses.A_BOLD,
        "tag_tty": curses.A_DIM,
        "last": curses.A_BOLD,
        "error": curses.A_BOLD | curses.A_REVERSE,
        "success": curses.A_BOLD,
        "bg": curses.A_NORMAL,
    }

    if not curses.has_colors():
        reset_tty_palette()
        if stdscr is not None:
            try:
                stdscr.bkgd(" ", curses.A_NORMAL)
            except curses.error:
                pass
        return attrs

    theme = get_theme(theme_id)

    try:
        curses.start_color()
        use_256 = getattr(curses, "COLORS", 8) >= 256

        # ─── Режим 1: 256-цветный терминал ─────────────────────────
        if use_256:
            reset_tty_palette()
            default_bg = -1
            try:
                curses.use_default_colors()
            except curses.error:
                default_bg = curses.COLOR_BLACK

            pal = theme.palette_256
            bg = theme.window_bg_256 if theme.window_bg_256 >= 0 else default_bg
            base_fg = theme.window_fg_256 if theme.window_fg_256 >= 0 else -1
            if bg != -1 and base_fg == -1:
                base_fg = pal["greeting"]

            curses.init_pair(1, pal["greeting"], bg)
            curses.init_pair(2, pal["selected_fg"], pal["selected_bg"])
            curses.init_pair(3, pal["unselected"], bg)
            curses.init_pair(4, pal["tty"], bg)
            curses.init_pair(5, pal["accent"], bg)
            curses.init_pair(6, pal["border"], bg)
            curses.init_pair(7, pal["dim"], bg)
            curses.init_pair(8, pal["countdown"], bg)
            curses.init_pair(9, pal["tag_x11"], bg)
            curses.init_pair(10, pal["tag_wayland"], bg)
            curses.init_pair(11, pal["tag_tty"], bg)
            curses.init_pair(12, pal["last"], bg)
            curses.init_pair(13, pal["error"], bg)
            curses.init_pair(14, pal["success"], bg)
            curses.init_pair(15, base_fg if bg != -1 else -1, bg)

            attrs["greeting"] = curses.color_pair(1) | curses.A_BOLD
            attrs["selected"] = curses.color_pair(2) | curses.A_BOLD
            attrs["unselected"] = curses.color_pair(3)
            attrs["tty"] = curses.color_pair(4)
            attrs["accent"] = curses.color_pair(5) | curses.A_BOLD
            attrs["border"] = curses.color_pair(6)
            attrs["dim"] = curses.color_pair(7)
            attrs["countdown"] = curses.color_pair(8) | curses.A_BOLD
            attrs["tag_x11"] = curses.color_pair(9)
            attrs["tag_wayland"] = curses.color_pair(10)
            attrs["tag_tty"] = curses.color_pair(11)
            attrs["last"] = curses.color_pair(12) | curses.A_BOLD
            attrs["error"] = curses.color_pair(13) | curses.A_BOLD
            attrs["success"] = curses.color_pair(14) | curses.A_BOLD
            attrs["bg"] = curses.color_pair(15) if bg != -1 else curses.A_NORMAL

            if stdscr is not None:
                try:
                    stdscr.bkgd(" ", attrs["bg"])
                    stdscr.touchwin()
                except curses.error:
                    pass
            return attrs

        # ─── Режим 2: Настоящий Linux TTY (16-цветная RGB-палитра) ─
        if _is_linux_vt():
            bg = curses.COLOR_BLACK
            curses.init_pair(1, curses.COLOR_WHITE, bg)
            curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_BLUE)
            curses.init_pair(3, curses.COLOR_CYAN, bg)
            curses.init_pair(4, curses.COLOR_GREEN, bg)
            curses.init_pair(5, curses.COLOR_MAGENTA, bg)
            curses.init_pair(6, curses.COLOR_BLUE, bg)
            curses.init_pair(7, curses.COLOR_WHITE, bg)
            curses.init_pair(8, curses.COLOR_YELLOW, bg)
            curses.init_pair(9, curses.COLOR_GREEN, bg)
            curses.init_pair(10, curses.COLOR_MAGENTA, bg)
            curses.init_pair(11, curses.COLOR_YELLOW, bg)
            curses.init_pair(12, curses.COLOR_RED, bg)
            curses.init_pair(13, curses.COLOR_RED, bg)
            curses.init_pair(14, curses.COLOR_CYAN, bg)
            curses.init_pair(15, curses.COLOR_WHITE, bg)

            vt_attrs = {
                "greeting": curses.color_pair(1) | curses.A_BOLD,
                "selected": curses.color_pair(2) | curses.A_BOLD,
                "unselected": curses.color_pair(3),
                "tty": curses.color_pair(4) | curses.A_BOLD,
                "accent": curses.color_pair(5) | curses.A_BOLD,
                "border": curses.color_pair(6) | curses.A_BOLD,
                "dim": curses.color_pair(7),
                "countdown": curses.color_pair(8) | curses.A_BOLD,
                "tag_x11": curses.color_pair(9),
                "tag_wayland": curses.color_pair(10),
                "tag_tty": curses.color_pair(11),
                "last": curses.color_pair(12) | curses.A_BOLD,
                "error": curses.color_pair(13),
                "success": curses.color_pair(14) | curses.A_BOLD,
                "bg": curses.color_pair(15),
            }

            if stdscr is not None:
                try:
                    stdscr.bkgd(" ", vt_attrs["bg"])
                except curses.error:
                    pass

            # Сбрасываем буфер ncurses (включая возможный ESC ] R от initscr),
            # чтобы палитра ESC ] P всегда применялась ПОСЛЕ него.
            try:
                curses.doupdate()
            except curses.error:
                pass

            if _apply_linux_vt_palette(theme):
                # На truecolor fbcon изменение палитры требует перерисовки
                # ячеек, чтобы уже нарисованные пиксели обновили свой RGB.
                if stdscr is not None:
                    try:
                        stdscr.clearok(True)
                    except curses.error:
                        pass
                return vt_attrs

        # ─── Режим 3: Улучшенный 8-цветный fallback ────────────────
        reset_tty_palette()
        default_bg = -1
        try:
            curses.use_default_colors()
        except curses.error:
            default_bg = curses.COLOR_BLACK

        pal = theme.palette_8
        bg = theme.window_bg_8 if theme.window_bg_8 >= 0 else default_bg
        is_light_8 = theme.window_bg_8 == curses.COLOR_WHITE
        base_fg = theme.window_fg_8 if theme.window_fg_8 >= 0 else -1
        if bg != -1 and base_fg == -1:
            base_fg = pal["greeting"]

        curses.init_pair(1, pal["greeting"], bg)
        curses.init_pair(2, pal["selected_fg"], pal["selected_bg"])
        curses.init_pair(3, pal["unselected"], bg)
        curses.init_pair(4, pal["tty"], bg)
        curses.init_pair(5, pal["accent"], bg)
        curses.init_pair(6, pal["border"], bg)
        curses.init_pair(7, pal["dim"], bg)
        curses.init_pair(8, pal["countdown"], bg)
        curses.init_pair(9, pal["tag_x11"], bg)
        curses.init_pair(10, pal["tag_wayland"], bg)
        curses.init_pair(11, pal["tag_tty"], bg)
        curses.init_pair(12, pal["last"], bg)
        curses.init_pair(13, pal["error"], bg)
        curses.init_pair(14, pal["success"], bg)
        curses.init_pair(15, base_fg if bg != -1 else -1, bg)

        # В 8-цветном режиме (особенно TERM=linux) A_BOLD на COLOR_BLACK
        # превращает чёрный в серый, поэтому для чёрного текста bold не ставим.
        bold_on_dark = 0 if is_light_8 else curses.A_BOLD
        unsel_bold = (
            curses.A_BOLD
            if (not is_light_8 and pal["unselected"] in (curses.COLOR_BLUE, curses.COLOR_RED))
            else 0
        )
        tty_bold = (
            curses.A_BOLD
            if (not is_light_8 and pal["tty"] in (curses.COLOR_BLUE, curses.COLOR_RED))
            else 0
        )
        sel_bold = (
            curses.A_BOLD if pal["selected_fg"] != curses.COLOR_BLACK else 0
        )
        greet_bold = (
            curses.A_BOLD if pal["greeting"] != curses.COLOR_BLACK else 0
        )

        attrs["greeting"] = curses.color_pair(1) | greet_bold
        attrs["selected"] = curses.color_pair(2) | sel_bold
        attrs["unselected"] = curses.color_pair(3) | unsel_bold
        attrs["tty"] = curses.color_pair(4) | tty_bold
        attrs["accent"] = curses.color_pair(5) | bold_on_dark
        attrs["border"] = curses.color_pair(6)
        attrs["dim"] = curses.color_pair(7)
        attrs["countdown"] = curses.color_pair(8) | bold_on_dark
        attrs["tag_x11"] = curses.color_pair(9)
        attrs["tag_wayland"] = curses.color_pair(10)
        attrs["tag_tty"] = curses.color_pair(11)
        attrs["last"] = curses.color_pair(12) | bold_on_dark
        attrs["error"] = curses.color_pair(13) | bold_on_dark
        attrs["success"] = curses.color_pair(14) | bold_on_dark
        attrs["bg"] = curses.color_pair(15) if bg != -1 else curses.A_NORMAL

        if stdscr is not None:
            try:
                stdscr.bkgd(" ", attrs["bg"])
                stdscr.touchwin()
            except curses.error:
                pass

    except curses.error:
        pass

    return attrs
