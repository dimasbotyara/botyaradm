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
import time
from pathlib import Path
from typing import Any

from config import BOOT_MARKER_FILE, TTY_OPTION_EXEC, atomic_write_text
from detector import get_session_desktop_env, get_session_type
from i18n import tr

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


# Слова-маркеры PAM-сообщений: по ним отличаем «пароль верный, но просрочен»
# от «пароль неверный». Тексты приходят от pam_unix на языке системы, поэтому
# список намеренно покрывает и английские, и русские формулировки.
_EXPIRED_MARKERS = (
    "expired",
    "no longer valid",
    "new one required",
    "change your password",
    "must change",
    "password has expired",
    "просроч",
    "устарел",
    "истек",
    "сменить пароль",
    "недействителен",
    "требуется новый",
)
_LOCKED_MARKERS = (
    "locked",
    "account is locked",
    "заблокир",
    "учётная запись заблокирована",
)


def classify_auth_failure(description: str) -> str:
    """
    Определяет причину ошибки greetd/PAM по тексту.

    Возвращает "expired" (пароль верный, но требует смены), "locked"
    (учётная запись заблокирована) или "invalid".
    """
    lowered = (description or "").lower()
    if any(marker in lowered for marker in _EXPIRED_MARKERS):
        return "expired"
    if any(marker in lowered for marker in _LOCKED_MARKERS):
        return "locked"
    return "invalid"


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

    def request(
        self,
        payload: dict[str, Any],
        *,
        retry_on_disconnect: bool = False,
    ) -> dict[str, Any]:
        """
        Отправляет JSON-запрос в greetd и возвращает JSON-ответ.

        `retry_on_disconnect` включается только для запросов, которые безопасно
        повторить. Раньше при любом OSError запрос отправлялся повторно — в том
        числе `post_auth_message_response` и `start_session`. Если первый запрос
        всё-таки дошёл до greetd, повторная отправка пароля могла быть
        обработана как «неверный пароль» (а повторный `start_session` —
        как «no session under configuration»).
        """
        sock = self._connect()
        try:
            return self._exchange(sock, payload)
        except (BrokenPipeError, ConnectionResetError):
            if not retry_on_disconnect:
                self.close()
                raise GreetdError(
                    "Connection to greetd was lost while sending the request",
                    error_type="ipc_error",
                )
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
            self.request({"type": "cancel_session"}, retry_on_disconnect=True)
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
        # "invalid" | "expired" | "locked" | "error" | ""
        self.failure_kind: str = ""
        # Можно ли просто попросить пароль ещё раз (иначе нужен полный рестарт)
        self.retryable: bool = True

    @property
    def password_expired(self) -> bool:
        """True, если greetd/PAM сообщил, что пароль верный, но просрочен."""
        return self.failure_kind == "expired"

    @property
    def account_locked(self) -> bool:
        """True, если greetd/PAM сообщил, что учётная запись заблокирована."""
        return self.failure_kind == "locked"

    @property
    def session_ready(self) -> bool:
        """True, если PAM-сессия прошла и готова к start_session."""
        return self.state == "ready"

    def failure_message(self) -> str:
        """
        Человекочитаемая причина последнего отказа.

        Для просроченного пароля объясняет, что делать (сменить пароль), —
        именно этот случай обычно выглядит как «и в dm, и по SSH пароль
        неверный».
        """
        if self.failure_kind == "expired":
            return tr("greetd_auth_expired")
        if self.failure_kind == "locked":
            return tr("greetd_auth_locked")
        if self.failure_kind == "stale":
            return tr("greetd_auth_stale")
        if self.failure_kind == "error":
            return self.error_text or tr("auth_state_unavailable", user=self.username)
        return tr("pwd_invalid")

    def _reset_error(self) -> None:
        self.error_text = ""
        self.error_type = ""
        self.retryable = True
        self.failure_kind = ""

    def _set_error(self, resp: dict[str, Any]) -> None:
        self.error_type = str(resp.get("error_type", "error"))
        self.error_text = str(resp.get("description", "Authentication failed"))
        # По документации greetd-ipc: error_type == "auth_error" — это именно
        # «не пустили по паролю», а "error" — любой другой сбой (IPC, PAM,
        # нет сессии под настройкой и т. п.). Раньше оба случая считались
        # «неверный пароль», из-за чего реальную причину было не видно.
        if self.error_type == "auth_error":
            self.failure_kind = classify_auth_failure(self.error_text)
            self.retryable = True
        else:
            self.failure_kind = "error"
            self.retryable = False
        if self.failure_kind in ("expired", "locked"):
            # Тот же пароль второй раз ничего не изменит: нужна смена пароля
            # или разблокировка учётной записи, а не повторный ввод.
            self.retryable = False
        lowered = self.error_text.lower()
        if "no session under configuration" in lowered:
            # Сессия PAM уже разобрана (например, наш же `cancel_session`
            # успел сработать раньше, чем пришёл ответ). Это НЕ неверный
            # пароль: просим вызывающий код начать вход заново.
            self.failure_kind = "stale"
            self.retryable = True
        elif "session not active" in lowered or "session already" in lowered:
            self.failure_kind = "stale"
            self.retryable = True
        self.state = "error"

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
                self._reset_error()
                self.info_messages.clear()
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
                self._set_error(resp)
                if self.failure_kind == "stale":
                    # PAM-сессия уже разобрана, и настоящая причина отказа
                    # потерялась бы вместе с ней. Спрашиваем состояние
                    # учётной записи напрямую — чаще всего пароль просто
                    # просрочен (chage -d 0 / истёк PASS_MAX_DAYS), и тогда
                    # PAM считает верный пароль «протухшим».
                    try:
                        from auth import get_account_state

                        state = get_account_state(self.username)
                    except Exception:
                        state = "unknown"
                    if state in ("password_expired", "account_expired"):
                        self.failure_kind = "expired"
                    elif state == "locked":
                        self.failure_kind = "locked"
                # `cancel_session` здесь НЕ вызываем: исходная сессия всё равно
                # уже завершилась с ошибкой, а лишний запрос по сокету только
                # плодит гонки (и «съедал» причину отказа в старой логике).
                return self.state

            self.state = "error"
            self.error_type = "ipc_error"
            self.error_text = f"Unexpected response from greetd: {resp!r}"
            self.retryable = False
            self.failure_kind = "error"
            return self.state

    def begin(self, username: str) -> str:
        """
        Начинает PAM-сессию в greetd для выбранного пользователя.

        ВАЖНО: если предыдущая незавершённая сессия отменяется через
        `cancel_session`, greetd обрабатывает отмену АСИНХРОННО. Сразу
        следующий `create_session` ещё видит старую сессию и отвечает
        "a session is already being configured" — а старый код трактовал это
        как «неверный пароль» и зацикливал экран ввода. Поэтому отмена и
        создание новой сессии идут отдельными вызовами, а при такой ошибке
        делается короткая пауза и повтор.
        """
        if self.state in ("ready", "prompt_secret", "prompt_visible"):
            self.cancel()
        self.username = username
        self.info_messages.clear()
        self._reset_error()
        resp = self._create_session_with_retry(username)
        state = self._consume_response(resp)
        # «no session under configuration» на этапе создания — почти всегда
        # последствие нашего же недавнего cancel_session: greetd ещё не успел
        # убрать старую сессию. Это не ошибка пароля и лечится повтором.
        for _ in range(2):
            if self.failure_kind != "stale":
                break
            time.sleep(0.2)
            self.username = username
            self.info_messages.clear()
            self._reset_error()
            resp = self._create_session_with_retry(username)
            state = self._consume_response(resp)
        return state

    def _create_session_with_retry(self, username: str) -> dict[str, Any]:
        """create_session с повтором на «сессия уже настраивается»."""
        attempts = 4
        resp: dict[str, Any] = {}
        for attempt in range(attempts):
            try:
                resp = self.client.create_session(username)
            except GreetdError as exc:
                # Транспорт может сам поднять исключение — «сессия уже
                # настраивается» всё равно лечится повтором, остальное нет.
                description = exc.description.lower()
                busy = (
                    "already being configured" in description
                    or "already scheduled" in description
                )
                if not busy or attempt == attempts - 1:
                    raise
                self.client.cancel_session()
                time.sleep(0.15 * (attempt + 1))
                continue
            if resp.get("type") != "error":
                return resp
            description = str(resp.get("description", "")).lower()
            busy = (
                "already being configured" in description
                or "already scheduled" in description
            )
            if not busy or attempt == attempts - 1:
                return resp
            # Даём greetd завершить отмену предыдущей сессии.
            self.client.cancel_session()
            time.sleep(0.15 * (attempt + 1))
        return resp

    def submit(self, answer: str) -> str:
        """Отправляет введённый пароль / код в greetd."""
        resp = self.client.post_auth_message_response(answer)
        return self._consume_response(resp)

    def submit_result(self, answer: str) -> tuple[bool, str]:
        """
        Отправляет ответ и возвращает (успех_этапа, текст_ошибки).

        Успех этапа — это и новый запрос ввода (например, «Retype new
        password:» после смены просроченного пароля), и готовая сессия.
        """
        try:
            state = self.submit(answer)
        except GreetdError as exc:
            return False, exc.description
        if state in ("ready", "prompt_secret", "prompt_visible"):
            return True, ""
        return False, self.failure_message()

    def cancel(self) -> None:
        """Отменяет текущую незапущенную PAM-сессию greetd."""
        if self.state in ("ready", "prompt_secret", "prompt_visible"):
            self.client.cancel_session()
        self.state = "idle"
        self.prompt_text = ""

    def restart(self, username: str) -> str:
        """
        Полный перезапуск PAM-сессии для нового пароля.

        Нужен после того, как пароль сменили или когда greetd сообщил
        несбрасываемую ошибку ("no session under configuration").
        """
        self.state = "idle"
        self.client.cancel_session()
        return self.begin(username)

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
