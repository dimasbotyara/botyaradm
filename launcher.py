"""
launcher.py — Запуск выбранной DE/WM.

Поддерживает:
  - X11 через startx
  - Wayland напрямую
  - TTY (просто возврат в shell)
  - Смену пользователя при запуске (если выбран другой пользователь)
"""

import os
import pwd
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from config import TTY_OPTION_EXEC
from detector import get_session_type
from greetd_ipc import (
    GreetdAuthSession,
    GreetdError,
    build_greetd_session_command,
    mark_session_launched_this_boot,
)
from history import record_launch, record_user_login
from i18n import tr
from themes import reset_tty_palette
from tui_utils import clear_terminal


def _target_home(username: str | None) -> Path:
    """Возвращает домашнюю директорию целевого пользователя."""
    if username:
        try:
            return Path(pwd.getpwnam(username).pw_dir)
        except KeyError:
            pass
    return Path.home()


def _create_xinitrc(exec_cmd: str, username: str | None = None) -> Path:
    """
    Создаёт временный .xinitrc для startx.
    Пишет в ~/.xinitrc.botyaradm чтобы не трогать пользовательский ~/.xinitrc.
    """
    home_dir = _target_home(username)
    xinitrc_path = home_dir / ".xinitrc.botyaradm"

    content = f"""#!/bin/sh
# Сгенерировано botyaradm — не редактируйте вручную!
# Этот файл перезаписывается при каждом запуске.

if [ -d /etc/X11/xinit/xinitrc.d ]; then
    for f in /etc/X11/xinit/xinitrc.d/?*.sh; do
        [ -x "$f" ] && . "$f"
    done
    unset f
fi

# Загружаем стандартные ресурсы X
if [ -f "$HOME/.Xresources" ]; then
    xrdb -merge "$HOME/.Xresources"
fi

if [ -f "$HOME/.xprofile" ]; then
    . "$HOME/.xprofile"
fi

# Запускаем DE/WM
exec {exec_cmd}
"""

    try:
        xinitrc_path.write_text(content, encoding="utf-8")
        xinitrc_path.chmod(0o755)
        if username and os.geteuid() == 0:
            pw = pwd.getpwnam(username)
            os.chown(xinitrc_path, pw.pw_uid, pw.pw_gid)
    except (OSError, KeyError) as e:
        print(tr("launch_xinitrc_err", err=e), file=sys.stderr)
        sys.exit(1)

    return xinitrc_path


def _switch_user_as_root(username: str) -> None:
    """Переключает UID/GID и окружение на целевого пользователя (при запуске от root)."""
    pw = pwd.getpwnam(username)
    os.environ["HOME"] = pw.pw_dir
    os.environ["USER"] = pw.pw_name
    os.environ["LOGNAME"] = pw.pw_name
    if pw.pw_shell:
        os.environ["SHELL"] = pw.pw_shell

    os.initgroups(pw.pw_name, pw.pw_gid)
    os.setgid(pw.pw_gid)
    os.setuid(pw.pw_uid)
    try:
        os.chdir(pw.pw_dir)
    except OSError:
        pass


def _current_username() -> str:
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return os.environ.get("USER") or ""


def _launch_x11(exec_cmd: str, username: str | None = None) -> None:
    """Запускает X11 сессию через startx."""
    current = _current_username()
    xinitrc = _create_xinitrc(exec_cmd, username)

    clear_terminal()

    if username and username != current:
        if os.geteuid() == 0:
            _switch_user_as_root(username)
            os.execvp("startx", ["startx", str(xinitrc)])
        else:
            cmd_str = f"startx {shlex.quote(str(xinitrc))}"
            os.execvp("su", ["su", "-", username, "-c", cmd_str])
    else:
        os.execvp("startx", ["startx", str(xinitrc)])


def _launch_wayland(exec_cmd: str, username: str | None = None) -> None:
    """Запускает Wayland сессию напрямую."""
    current = _current_username()
    os.environ["XDG_SESSION_TYPE"] = "wayland"

    clear_terminal()

    if username and username != current:
        if os.geteuid() == 0:
            _switch_user_as_root(username)
            parts = exec_cmd.split()
            os.execvp(parts[0], parts)
        else:
            cmd_str = f"XDG_SESSION_TYPE=wayland exec {exec_cmd}"
            os.execvp("su", ["su", "-", username, "-c", cmd_str])
    else:
        parts = exec_cmd.split()
        os.execvp(parts[0], parts)


def _stay_in_tty() -> None:
    """Пользователь выбрал остаться в TTY."""
    clear_terminal()


def execute_power_action(action: str) -> tuple[bool, str]:
    """
    Выполняет действие управления питанием: 'reboot', 'poweroff' или 'suspend'.
    Возвращает (успех, сообщение_об_ошибке).
    """
    candidates_map: dict[str, list[list[str]]] = {
        "reboot": [
            ["systemctl", "reboot"],
            ["loginctl", "reboot"],
            ["reboot"],
            ["shutdown", "-r", "now"],
        ],
        "poweroff": [
            ["systemctl", "poweroff"],
            ["loginctl", "poweroff"],
            ["poweroff"],
            ["shutdown", "-h", "now"],
        ],
        "suspend": [
            ["systemctl", "suspend"],
            ["loginctl", "suspend"],
        ],
    }
    candidates = candidates_map.get(action)
    if not candidates:
        return False, tr("power_unknown_action", action=action)

    chosen_cmd: list[str] | None = None
    for cmd in candidates:
        if shutil.which(cmd[0]) is not None:
            chosen_cmd = cmd
            break

    if chosen_cmd is None:
        return False, tr("power_no_tool")

    reset_tty_palette()
    clear_terminal()

    try:
        proc = subprocess.run(
            chosen_cmd,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, tr("power_exec_err", cmd=" ".join(chosen_cmd), err=exc)

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        detail = err[0] if err else tr("power_exit_code", code=proc.returncode)
        return False, tr("power_cmd_failed", cmd=" ".join(chosen_cmd), detail=detail)

    return True, ""


def launch_greetd(
    auth_session: GreetdAuthSession,
    exec_cmd: str,
    display_name: str,
    username: str,
) -> tuple[bool, str]:
    """
    Запускает выбранную сессию (Wayland / X11 / TTY) через демон greetd.

    Возвращает (True, ""), если команда успешно передана в greetd (после чего
    botyaradm должен завершиться с кодом 0, уступая VT запускаемой сессии),
    либо (False, сообщение_об_ошибке).
    """
    try:
        cmd, env = build_greetd_session_command(exec_cmd, username)
    except GreetdError as exc:
        if exc.error_type == "x11_missing_startx":
            return False, tr("greetd_no_startx")
        return False, exc.description

    if exec_cmd != TTY_OPTION_EXEC:
        record_launch(exec_cmd, display_name)
    # Запоминаем пользователя: следующий раз он будет первым в списке выбора.
    if username:
        record_user_login(username)

    mark_session_launched_this_boot()

    try:
        resp = auth_session.client.start_session(cmd, env)
        # Совместимость со старыми версиями greetd без поля env
        if (
            resp.get("type") == "error"
            and "env" in str(resp.get("description", "")).lower()
        ):
            env_prefix = " ".join(
                f"{k}={shlex.quote(v)}"
                for item in env
                for k, _, v in [item.partition("=")]
                if k
            )
            wrapped_cmd = (
                [f"/usr/bin/env {env_prefix} {cmd[0]}"]
                if env_prefix and cmd
                else cmd
            )
            resp = auth_session.client.request({"type": "start_session", "cmd": wrapped_cmd})
    except GreetdError as exc:
        auth_session.cancel()
        return False, exc.description

    if resp.get("type") != "success":
        detail = str(resp.get("description") or tr("greetd_start_failed"))
        auth_session.cancel()
        return False, detail

    auth_session.mark_started()
    auth_session.client.close()
    reset_tty_palette()
    clear_terminal()
    return True, ""


def launch(
    exec_cmd: str,
    display_name: str,
    username: str | None = None,
) -> None:
    """
    Главная функция запуска (автономный режим без greetd).

    Определяет тип сессии и запускает соответствующим образом.
    Записывает выбор в историю перед запуском.
    """
    if exec_cmd == TTY_OPTION_EXEC:
        _stay_in_tty()
        return

    record_launch(exec_cmd, display_name)
    if username:
        record_user_login(username)
    mark_session_launched_this_boot()

    session_type = get_session_type(exec_cmd)

    if session_type == "wayland":
        _launch_wayland(exec_cmd, username=username)
    else:
        _launch_x11(exec_cmd, username=username)

    print(tr("launch_failed", name=display_name), file=sys.stderr)
    print(tr("launch_cmd", cmd=exec_cmd), file=sys.stderr)
    sys.exit(1)
