"""
greetd_ipc.py — Интеграция botyaradm с демоном дисплей-менеджера greetd.

Реализует протокол IPC greetd поверх UNIX-сокета ($GREETD_SOCK) без единой
сторонней библиотеки (только стандартные socket, struct, json, os, pwd, shlex).

Также отслеживает факт запуска сессии в рамках текущей загрузки ядра
(/proc/sys/kernel/random/boot_id), чтобы при нажатии «Выход» (Logout) в DE/WM
возврат в botyaradm происходил БЕЗ таймера автовыбора сессии.
"""

from __future__ import annotations

import json
import os
import pwd
import shlex
import shutil
import socket
import struct
from pathlib import Path
from typing import Any

from config import BOOT_MARKER_FILE, TTY_OPTION_EXEC, atomic_write_text
from detector import get_session_desktop_env, get_session_type

_BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")
_NOLOGIN_SHELLS = frozenset({"nologin", "false", "sync", "halt", "shutdown"})
_XSESSION_WRAPPER = Path(__file__).resolve().parent / "xsession-wrapper.sh"


def is_greetd_mode(args: list[str] | None = None) -> bool:
    """Возвращает True, если botyaradm запущен в режиме greeter для greetd."""
    if args and "--greetd" in args:
        return True
    return bool(os.environ.get("GREETD_SOCK", "").strip())


def has_greetd_socket() -> bool:
    """Проверяет наличие и существование UNIX-сокета GREETD_SOCK."""
    sock_path = os.environ.get("GREETD_SOCK", "").strip()
    if not sock_path:
        return False
    return Path(sock_path).exists()


# ─── Отслеживание возврата из DE/WM в текущей загрузке ───────────────────────


def get_current_boot_id() -> str:
    """Возвращает уникальный идентификатор текущей загрузки ядра Linux."""
    try:
        if _BOOT_ID_PATH.is_file():
            boot_id = _BOOT_ID_PATH.read_text(encoding="utf-8").strip()
            if boot_id:
                return boot_id
    except OSError:
        pass
    return "boot-fallback"


def _boot_marker_candidates() -> list[Path]:
    """Возвращает пути для хранения маркера запущенной сессии."""
    tmp_marker = Path(f"/tmp/botyaradm-boot-{os.getuid()}")
    if BOOT_MARKER_FILE == tmp_marker:
        return [BOOT_MARKER_FILE]
    return [BOOT_MARKER_FILE, tmp_marker]


def was_session_launched_this_boot() -> bool:
    """
    Возвращает True, если в текущей загрузке системы botyaradm уже запускал
    сессию (то есть пользователь вышел из DE/WM обратно в botyaradm).
    """
    current_boot = get_current_boot_id()
    for path in _boot_marker_candidates():
        try:
            if path.is_file():
                saved = path.read_text(encoding="utf-8").strip()
                if saved == current_boot:
                    return True
        except OSError:
            continue
    return False


def mark_session_launched_this_boot() -> None:
    """
    Записывает идентификатор текущей загрузки перед стартом сессии,
    чтобы при последующем выходе («Выход» в DE) не срабатывал автозапуск.
    """
    current_boot = get_current_boot_id()
    for path in _boot_marker_candidates():
        if atomic_write_text(path, current_boot + "\n"):
            return


# ─── Клиент IPC протокола greetd ────────────────────────────────────────────


class GreetdError(Exception):
    """Ошибка протокола или соединения greetd."""

    def __init__(self, description: str, error_type: str = "error") -> None:
        super().__init__(description)
        self.description = description
        self.error_type = error_type


class GreetdClient:
    """
    Низкоуровневый клиент UNIX-сокета greetd.

    Формат пакета greetd_ipc:
      [4 байта длины в нативном порядке байт (=I)] + [UTF-8 JSON payload].
    """

    def __init__(self, sock_path: str | None = None, timeout: float = 30.0) -> None:
        resolved = (sock_path or os.environ.get("GREETD_SOCK") or "").strip()
        if not resolved:
            raise GreetdError("GREETD_SOCK is not set", error_type="ipc_error")
        self.sock_path = resolved
        self.timeout = timeout
        self._sock: socket.socket | None = None

    def _connect(self) -> socket.socket:
        if self._sock is not None:
            return self._sock
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            sock.connect(self.sock_path)
            self._sock = sock
            return sock
        except OSError as exc:
            raise GreetdError(
                f"Failed to connect to greetd socket ({self.sock_path}): {exc}",
                error_type="ipc_error",
            ) from exc

    def close(self) -> None:
        """Закрывает соединение с сокетом greetd."""
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def _recv_exact(self, sock: socket.socket, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            try:
                piece = sock.recv(size - len(chunks))
            except OSError as exc:
                raise GreetdError(
                    f"Socket read error from greetd: {exc}",
                    error_type="ipc_error",
                ) from exc
            if not piece:
                raise GreetdError(
                    "Connection closed unexpectedly by greetd",
                    error_type="ipc_error",
                )
            chunks.extend(piece)
        return bytes(chunks)

    def _exchange(self, sock: socket.socket, payload: dict[str, Any]) -> dict[str, Any]:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        header = struct.pack("=I", len(raw))
        sock.sendall(header + raw)

        resp_hdr = self._recv_exact(sock, 4)
        (resp_len,) = struct.unpack("=I", resp_hdr)
        if resp_len > 1024 * 1024:
            raise GreetdError(
                f"Response from greetd is unexpectedly large ({resp_len} bytes)",
                error_type="ipc_error",
            )
        resp_raw = self._recv_exact(sock, resp_len)
        try:
            parsed = json.loads(resp_raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GreetdError(
                f"Invalid JSON from greetd: {exc}",
                error_type="ipc_error",
            ) from exc
        if not isinstance(parsed, dict):
            raise GreetdError("Unexpected non-object JSON from greetd", error_type="ipc_error")
        return parsed

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Отправляет JSON-запрос в greetd и возвращает JSON-ответ."""
        sock = self._connect()
        try:
            return self._exchange(sock, payload)
        except (BrokenPipeError, ConnectionResetError):
            # Переоткрываем сокет один раз, если демон закрыл старый дескриптор
            self.close()
            sock = self._connect()
            return self._exchange(sock, payload)
        except OSError as exc:
            self.close()
            raise GreetdError(
                f"Failed to communicate with greetd: {exc}",
                error_type="ipc_error",
            ) from exc

    def create_session(self, username: str) -> dict[str, Any]:
        return self.request({"type": "create_session", "username": username})

    def post_auth_message_response(self, response: str | None = None) -> dict[str, Any]:
        req: dict[str, Any] = {"type": "post_auth_message_response"}
        if response is not None:
            req["response"] = response
        return self.request(req)

    def start_session(
        self,
        cmd: list[str],
        env: list[str] | None = None,
    ) -> dict[str, Any]:
        req: dict[str, Any] = {
            "type": "start_session",
            "cmd": cmd,
            "env": list(env) if env else [],
        }
        return self.request(req)

    def cancel_session(self) -> None:
        """Безопасно отменяет незапущенную сессию greetd (игнорируя ошибки)."""
        try:
            self.request({"type": "cancel_session"})
        except GreetdError:
            pass


# ─── Высокоуровневая PAM-авторизация через greetd ───────────────────────────


class GreetdAuthSession:
    """
    Управляет жизненным циклом PAM-сессии greetd от create_session до start_session.
    """

    def __init__(self, client: GreetdClient | None = None) -> None:
        self.client = client or GreetdClient()
        self.username: str = ""
        self.state: str = "idle"  # idle | ready | prompt_secret | prompt_visible | error
        self.prompt_text: str = ""
        self.info_messages: list[str] = []
        self.error_text: str = ""
        self.error_type: str = ""

    def _consume_response(self, resp: dict[str, Any]) -> str:
        """
        Обрабатывает ответ greetd, автоматически подтверждая информационные
        сообщения PAM ('info' / 'error'), пока не дойдёт до запроса ввода,
        успешного завершения или финальной ошибки.
        """
        while True:
            msg_kind = resp.get("type")
            if msg_kind == "success":
                self.state = "ready"
                self.prompt_text = ""
                self.error_text = ""
                self.error_type = ""
                return self.state

            if msg_kind == "auth_message":
                am_type = str(resp.get("auth_message_type", ""))
                am_text = str(resp.get("auth_message", "")).strip()
                if am_type in ("info", "error"):
                    if am_text:
                        self.info_messages.append(am_text)
                    resp = self.client.post_auth_message_response(None)
                    continue
                if am_type == "visible":
                    self.state = "prompt_visible"
                    self.prompt_text = am_text
                    return self.state
                # По умолчанию трактуем как secret (пароль)
                self.state = "prompt_secret"
                self.prompt_text = am_text
                return self.state

            if msg_kind == "error":
                self.state = "error"
                self.error_type = str(resp.get("error_type", "error"))
                self.error_text = str(resp.get("description", "Authentication failed"))
                self.client.cancel_session()
                return self.state

            self.state = "error"
            self.error_type = "ipc_error"
            self.error_text = f"Unexpected response from greetd: {resp!r}"
            self.client.cancel_session()
            return self.state

    def begin(self, username: str) -> str:
        """Начинает PAM-сессию в greetd для выбранного пользователя."""
        if self.state in ("ready", "prompt_secret", "prompt_visible"):
            self.client.cancel_session()
        self.username = username
        self.info_messages.clear()
        self.error_text = ""
        self.error_type = ""
        resp = self.client.create_session(username)
        return self._consume_response(resp)

    def submit(self, answer: str) -> str:
        """Отправляет введённый пароль / код в greetd."""
        resp = self.client.post_auth_message_response(answer)
        return self._consume_response(resp)

    def cancel(self) -> None:
        """Отменяет текущую незапущенную PAM-сессию greetd."""
        if self.state in ("ready", "prompt_secret", "prompt_visible"):
            self.client.cancel_session()
        self.state = "idle"

    def mark_started(self) -> None:
        """Помечает сессию как успешно переданную на запуск в greetd."""
        self.state = "started"

    def close(self) -> None:
        """Отменяет незавершённую сессию и закрывает сокет."""
        self.cancel()
        self.client.close()


# ─── Формирование команд запуска сессии для greetd ──────────────────────────


def _resolve_user_shell(username: str) -> str:
    """Определяет интерактивную оболочку пользователя для входа в TTY."""
    try:
        shell = pwd.getpwnam(username).pw_shell
        if (
            shell
            and Path(shell).is_file()
            and Path(shell).name not in _NOLOGIN_SHELLS
        ):
            return shell
    except KeyError:
        pass
    for candidate in ("/bin/bash", "/usr/bin/bash", "/bin/sh"):
        if Path(candidate).is_file():
            return candidate
    return "/bin/sh"


def build_greetd_session_command(
    exec_cmd: str,
    username: str,
) -> tuple[list[str], list[str]]:
    """
    Формирует (cmd, env) для передачи в greetd `start_session`.

    ВАЖНО (особенность демона greetd):
    `greetd` НЕ вызывает execvp(cmd[0], cmd) напрямую — в `session/worker.rs`
    он склеивает массив через пробел (`cmd.join(" ")`) и выполняет:
      /bin/sh -c "[ -f /etc/profile ] && . /etc/profile;
                  [ -f $HOME/.profile ] && . $HOME/.profile;
                  exec <cmd.join(' ')>"
    Поэтому `cmd` ВСЕГДА должен быть списком ровно из одного корректно
    экранированного shell-выражения (аналогично tuigreet и agreety).

    Поддерживает:
      - TTY (__tty__): интерактивный login-shell выбранного пользователя
      - Wayland: прямой `exec <exec_cmd>` с XDG-переменными окружения
      - X11: запуск `xsession-wrapper.sh <exec_cmd>` (создаёт ~/.xinitrc.botyaradm,
             подгружает xinitrc.d / .Xresources / .xprofile и делает exec startx)
    """
    if exec_cmd == TTY_OPTION_EXEC:
        user_shell = _resolve_user_shell(username)
        return (
            [f"{shlex.quote(user_shell)} -l"],
            ["XDG_SESSION_TYPE=tty"],
        )

    session_type = get_session_type(exec_cmd)
    desktop_env = get_session_desktop_env(exec_cmd, session_type)

    if session_type == "wayland":
        return ([exec_cmd], desktop_env)

    # X11-сессия: создаём ~/.xinitrc.botyaradm уже от имени пользователя сессии
    # (так как greeter не имеет прав записи в /home/<username>).
    if shutil.which("startx") is None:
        raise GreetdError(
            "startx (xorg-xinit) is not installed — required for X11 sessions",
            error_type="x11_missing_startx",
        )

    if _XSESSION_WRAPPER.is_file():
        return (
            [f"/bin/sh {shlex.quote(str(_XSESSION_WRAPPER))} {shlex.quote(exec_cmd)}"],
            desktop_env,
        )

    xinitrc_content = (
        "#!/bin/sh\n"
        "# Сгенерировано botyaradm (greetd) — не редактируйте вручную!\n"
        "# Этот файл перезаписывается при каждом запуске.\n\n"
        "if [ -d /etc/X11/xinit/xinitrc.d ]; then\n"
        "    for f in /etc/X11/xinit/xinitrc.d/?*.sh; do\n"
        '        [ -x "$f" ] && . "$f"\n'
        "    done\n"
        "    unset f\n"
        "fi\n\n"
        'if [ -f "$HOME/.Xresources" ]; then\n'
        '    xrdb -merge "$HOME/.Xresources"\n'
        "fi\n\n"
        'if [ -f "$HOME/.xprofile" ]; then\n'
        '    . "$HOME/.xprofile"\n'
        "fi\n\n"
        f"exec {exec_cmd}\n"
    )
    x11_script = (
        'XINITRC="$HOME/.xinitrc.botyaradm" && '
        f"printf '%s' {shlex.quote(xinitrc_content)} > \"$XINITRC\" && "
        'chmod 755 "$XINITRC" && '
        'exec startx "$XINITRC"'
    )
    return (
        [f"/bin/sh -c {shlex.quote(x11_script)}"],
        desktop_env,
    )
