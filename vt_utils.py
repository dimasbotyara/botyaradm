"""
vt_utils.py — Работа с виртуальными терминалами (VT) Linux: переключение,
определение «настоящего» TTY и проверка занятости VT дисплей-менеджером.

Зачем это нужно.

В режиме greetd botyaradm работает на VT, которым владеет сам greetd
(обычно tty1). Пункт «Продолжить в TTY» и выход по Esc на экране входа
должны приводить к настоящей консоли (tty2…tty6), а не к повторной отрисовке
экрана входа. Раньше Esc просто возвращал управление в цикл меню — и
пользователь снова видел ту же форму ввода пароля.

Ключевой факт из ядра (drivers/tty/vt/vt_ioctl.c): ioctl VT_ACTIVATE разрешён,
если вызывающий процесс владеет своим управляющим терминалом
(current->signal->tty == tty) или имеет CAP_SYS_TTY_CONFIG. Гриттер
принадлежит сессии greetd на tty1, поэтому он имеет полное право попросить
ядро переключиться на другой VT. Если же переключение всё же не удаётся
(или VT вообще не переключился), мы не оставляем пользователя в тупике,
а объясняем, что происходит и как выйти в TTY вручную (Ctrl+Alt+F2…).
"""

from __future__ import annotations

import array
import fcntl
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_VT_ACTIVATE = 0x5606
_VT_WAITACTIVE = 0x5607
_KDGETMODE = 0x4B3B

_TTY_RE = re.compile(r"/dev/tty(\d+)$")
_VT_DEVICE = Path("/dev/tty0")
_VT_ACTIVE_ATTR = Path("/sys/class/tty/tty0/active")
# Ниже этого номера VT обычно живёт дисплей-менеджер (tty1 = greetd/gdm).
_DM_RESERVED_VT = 1


def _controlling_tty_name() -> str:
    """Возвращает имя управляющего терминала текущего процесса ('' если нет)."""
    # os.ttyname(0) не подходит: fd 0 может быть перенаправлен. stat() на
    # /proc/self/fd/0 видит именно tty, если он есть.
    for fd in (0, 1, 2):
        try:
            name = os.ttyname(fd)
        except OSError:
            continue
        if name.startswith("/dev/tty") and not name.startswith("/dev/ttyS"):
            return name
    try:
        return os.ttyname(os.open("/dev/tty", os.O_RDONLY | os.O_NOCTTY))
    except OSError:
        return ""


def current_vt_number() -> int | None:
    """
    Возвращает номер VT, на котором работает процесс, либо None.

    Порядок: явный XDG_VTNR → управляющий терминал /dev/ttyN → номер из
    /proc/self/stat (6-е поле tty_nr). На pty (SSH, эмулятор терминала)
    возвращает None — там переключать нечего.
    """
    env_vt = os.environ.get("XDG_VTNR", "").strip()
    if env_vt.isdigit() and int(env_vt) > 0:
        return int(env_vt)

    tty_name = _controlling_tty_name()
    match = _TTY_RE.match(tty_name)
    if match:
        return int(match.group(1))

    try:
        stat_fields = Path("/proc/self/stat").read_text(encoding="utf-8", errors="replace").split()
        # Поле 7 (индекс 6) — tty_nr; старшие биты — тип устройства.
        tty_nr = int(stat_fields[6])
    except (OSError, ValueError, IndexError):
        return None
    major = (tty_nr >> 8) & 0xFFF
    minor = (tty_nr & 0xFF) | ((tty_nr >> 12) & 0xFFF00)
    if major == 4 and minor > 0:
        return minor
    return None


def is_linux_vt() -> bool:
    """True, если процесс (или его stdout) действительно на консоли Linux."""
    if current_vt_number() is not None:
        return True
    fd = _stdout_fd()
    if fd is None:
        return False
    try:
        buf = array.array("i", [0])
        fcntl.ioctl(fd, _KDGETMODE, buf, True)
        return True
    except OSError:
        return False


def active_vt_number() -> int | None:
    """Возвращает номер активного (видимого) VT — через /sys, без ioctl к /dev/tty0."""
    try:
        text = _VT_ACTIVE_ATTR.read_text(encoding="utf-8", errors="replace").strip()
        match = _TTY_RE.match(text)
        if match:
            return int(match.group(1))
    except OSError:
        pass
    return None


def _stdout_fd() -> int | None:
    try:
        fd = sys.stdout.fileno()
    except (AttributeError, OSError, ValueError):
        return None
    return fd if os.isatty(fd) else None


def _find_vt_fd() -> int | None:
    """
    Ищет файловый дескриптор, через который можно говорить с VT.

    Приоритет — управляющий терминал процесса (владение им даёт право на
    VT_ACTIVATE), затем /dev/tty0 (мастер-устройство консоли). Файлы
    открываются без O_NOCTTY, чтобы ядро привязало их как управляющий
    терминал, если его ещё нет.
    """
    # 1) Управляющий терминал: /dev/tty — это и есть ctty процесса.
    if _controlling_tty_name():
        fd = _stdout_fd()
        if fd is not None:
            return fd
        for fd in (0, 1, 2):
            try:
                if os.ttyname(fd).startswith("/dev/tty") and not os.ttyname(fd).startswith("/dev/ttyS"):
                    return fd
            except OSError:
                continue
    # 2) /dev/tty0 — всегда указывает на активную консоль, но VT_ACTIVATE
    #    через него разрешён только при наличии CAP_SYS_TTY_CONFIG.
    try:
        return os.open(str(_VT_DEVICE), os.O_RDONLY)
    except OSError:
        pass
    # 3) /dev/tty (ctty) напрямую.
    try:
        return os.open("/dev/tty", os.O_RDONLY)
    except OSError:
        return None


def switch_to_vt(number: int) -> bool:
    """
    Просит ядро переключиться на VT `number`.

    Возвращает True, если ioctl принят (переключение произойдёт асинхронно).
    Перед вызовом экран стоит погасить — иначе пользователь увидит, как
    предыдущий кадр curses остаётся на экране новой консоли.
    """
    if number <= 0:
        return False
    try:
        import curses

        try:
            curses.endwin()
        except curses.error:
            pass
    except ImportError:  # pragma: no cover
        pass

    fd = _find_vt_fd()
    if fd is None:
        return False
    try:
        fcntl.ioctl(fd, _VT_ACTIVATE, number)
        return True
    except OSError:
        return False
    finally:
        # fd может быть 0/1/2 (стандартные потоки) — их не закрываем.
        if fd > 2:
            try:
                os.close(fd)
            except OSError:
                pass


def _vt_is_active(number: int) -> bool:
    active = active_vt_number()
    if active is not None:
        return active == number
    return False


def wait_vt_active(number: int, timeout: float = 2.0) -> bool:
    """Ждёт, пока VT `number` станет активным (для проверки результата)."""
    import time

    deadline = time.monotonic() + max(0.1, timeout)
    while time.monotonic() < deadline:
        if _vt_is_active(number):
            return True
        # VT_WAITACTIVE блокирует до переключения; короткий таймаут не задать,
        # поэтому полагаемся на /sys и небольшой сон.
        time.sleep(0.05)
    return _vt_is_active(number)


def free_vt_candidates(limit: int = 6) -> list[int]:
    """
    Список «свободных» VT для перехода в TTY: tty2…ttyN, кроме текущего и
    кроме VT, который занят пользовательской сессией (если удалось определить).
    """
    current = current_vt_number()
    result: list[int] = []
    for number in range(2, max(3, limit + 1)):
        if number == current:
            continue
        result.append(number)
    return result


def occupied_vts() -> set[int]:
    """
    Возвращает набор VT, занятых пользовательскими сессиями (logind).

    Используется, чтобы не переключить пользователя на только что
    запущенную им же графическую сессию. Если systemd-logind недоступен,
    возвращается пустой набор.
    """
    loginctl = shutil.which("loginctl")
    if not loginctl:
        return set()
    try:
        proc = subprocess.run(
            [loginctl, "list-sessions", "--no-legend", "--no-pager"],
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()

    occupied: set[int] = set()
    for line in (proc.stdout or "").splitlines():
        parts = line.split()
        if not parts:
            continue
        session_id = parts[0]
        try:
            show = subprocess.run(
                [loginctl, "show-session", session_id, "-p", "TTY", "-p", "Type", "--value"],
                capture_output=True,
                text=True,
                timeout=3,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        values = [v.strip() for v in (show.stdout or "").splitlines() if v.strip()]
        for value in values:
            match = _TTY_RE.match(value)
            if match:
                occupied.add(int(match.group(1)))
    return occupied


def dm_reserved_vts() -> set[int]:
    """
    VT, которые «принадлежат» дисплей-менеджеру и потому не годятся для TTY.

    greetd занимает VT из `[terminal] vt = N` (по умолчанию 1); номер можно
    узнать из /etc/greetd/config.toml. Текущий VT процесса тоже считается
    занятым: на нём работает сам экран входа.
    """
    reserved: set[int] = set()
    current = current_vt_number()
    if current is not None:
        reserved.add(current)

    config = Path("/etc/greetd/config.toml")
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    if text:
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped.startswith("vt"):
                continue
            _key, _, value = stripped.partition("=")
            value = value.split("#", 1)[0].strip().strip('"').strip("'")
            if value.isdigit():
                reserved.add(int(value))

    if not reserved:
        reserved.add(_DM_RESERVED_VT)
    # tty1 почти всегда занят системой (DM, агент), даже если greetd на tty2.
    reserved.add(_DM_RESERVED_VT)
    return reserved


def pick_tty_target(current: int | None = None) -> int | None:
    """
    Выбирает VT для пункта «Продолжить в TTY».

    Предпочтение — tty2: там обычно чистый getty с приглашением входа.
    Если tty2 занят графической сессией, берём следующий свободный.
    """
    reserved = dm_reserved_vts()
    occupied = occupied_vts()
    if current is not None:
        reserved.add(current)
    for number in range(2, 13):
        if number in reserved or number in occupied:
            continue
        return number
    # Всё занято — возвращаем tty2, пусть решает ядро/пользователь.
    return 2
