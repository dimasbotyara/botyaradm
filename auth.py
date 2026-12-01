"""
auth.py — Поиск пользователей системы и проверка пароля без сторонних библиотек.

Особое внимание здесь уделено не только «пароль верный / неверный», но и тому,
**почему** вход не удался. На практике самые частые причины «пароль не
подходит» (и в дисплей-менеджере, и по SSH одновременно) такие:

  • пароль просрочен (`chage -d 0`, истёк `PASS_MAX_DAYS`) — PAM говорит
    «Authentication token is no longer valid», а `pam_unix` при этом
    действительно проверяет пароль и подтверждает его правильность;
  • учётная запись заблокирована (`passwd -l` / `usermod -L`);
  • у пользователя вообще нет пароля (`passwd -d`, статус `NP`);
  • сработал `pam_faillock` / `pam_tally2` после серии неудачных попыток;
  • PAM-стек для сервиса сломан (нет нужного файла в /etc/pam.d).

Поэтому результат проверки — не просто bool, а PasswordCheck со статусом и
готовым человекочитаемым объяснением (см. verify_password_result()).
"""

import ctypes
import ctypes.util
import os
import pty
import pwd
import select
import shutil
import subprocess
import time
from pathlib import Path
from collections.abc import Callable
from typing import Literal

from i18n import tr

_NOLOGIN_SHELLS = {"nologin", "false", "sync", "halt", "shutdown"}
_SERVICE_USERS = {
    "greeter",
    "_greetd",
    "greetd",
    "sddm",
    "gdm",
    "Debian-gdm",
    "gnome-initial-setup",
    "lightdm",
    "lxdm",
    "ly",
    "slim",
    "xdm",
    "cosmic-greeter",
    "nobody",
}

# ─── Коды завершения PAM (pam_strerror) ──────────────────────────────────────
PAM_SUCCESS = 0
PAM_OPEN_ERR = 1
PAM_SYMBOL_ERR = 2
PAM_SERVICE_ERR = 3
PAM_SYSTEM_ERR = 4
PAM_BUF_ERR = 5
PAM_PERM_DENIED = 6
PAM_AUTH_ERR = 7
PAM_CRED_INSUFFICIENT = 8
PAM_AUTHINFO_UNAVAIL = 9
PAM_USER_UNKNOWN = 10
PAM_MAXTRIES = 11
PAM_NEW_AUTHTOK_REQD = 12
PAM_ACCT_EXPIRED = 13
PAM_SESSION_ERR = 14
PAM_CRED_UNAVAIL = 15
PAM_CRED_EXPIRED = 16
PAM_CRED_ERR = 17
PAM_NO_MODULE_DATA = 18
PAM_CONV_ERR = 19
PAM_AUTHTOK_ERR = 20
PAM_AUTHTOK_RECOVERY_ERR = 21
PAM_AUTHTOK_LOCK_BUSY = 22
PAM_AUTHTOK_DISABLE_AGING = 23
PAM_IGNORE = 25
PAM_ABORT = 26
PAM_AUTHTOK_EXPIRED = 27
PAM_MODULE_UNKNOWN = 28
PAM_BAD_ITEM = 29
PAM_CONV_AGAIN = 30
PAM_INCOMPLETE = 31

# Коды, означающие «пароль проверен и не подошёл» (или пользователь неизвестен).
# Любой ДРУГОЙ код — это сбой самой подсистемы PAM, а не неверный пароль.
_PAM_AUTH_FAILURES = frozenset({
    PAM_AUTH_ERR,
    PAM_PERM_DENIED,
    PAM_CRED_INSUFFICIENT,
    PAM_AUTHINFO_UNAVAIL,
    PAM_USER_UNKNOWN,
    PAM_MAXTRIES,
    PAM_AUTHTOK_ERR,
    PAM_AUTHTOK_RECOVERY_ERR,
    PAM_AUTHTOK_LOCK_BUSY,
    PAM_AUTHTOK_DISABLE_AGING,
    PAM_AUTHTOK_EXPIRED,
})

# «Пароль верный, но нужен новый» — приходит из pam_acct_mgmt, а не из
# pam_authenticate (именно на этом спотыкается вход: дисплей-менеджер видит
# «Authentication failure», хотя пароль правильный).
_PAM_ACCT_EXPIRED_CODES = frozenset({PAM_NEW_AUTHTOK_REQD, PAM_ACCT_EXPIRED})

AccountState = Literal[
    "ok",
    "password_expired",
    "account_expired",
    "locked",
    "no_password",
    "unknown",
]

_PASSWORD_REQUIRED_STATES = frozenset({"password_expired", "account_expired"})


def get_current_username() -> str:
    """Возвращает имя текущего пользователя процесса."""
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return os.environ.get("USER") or os.environ.get("LOGNAME") or "user"


def get_system_users() -> list[str]:
    """
    Возвращает список реальных пользователей системы (UID >= 1000 и текущий).
    Текущий пользователь ставится первым, остальные отсортированы по UID.
    """
    current = get_current_username()
    current_uid = os.getuid()
    candidates: list[tuple[int, str]] = []

    try:
        entries = pwd.getpwall()
    except OSError:
        return [current]

    for entry in entries:
        if entry.pw_name in _SERVICE_USERS:
            continue

        shell_name = Path(entry.pw_shell).name if entry.pw_shell else ""
        if shell_name in _NOLOGIN_SHELLS or not entry.pw_shell:
            continue

        is_human = 1000 <= entry.pw_uid < 65534
        is_regular_current = (
            entry.pw_uid == current_uid
            and current_uid >= 500
            and not os.environ.get("GREETD_SOCK")
        )
        if is_human or is_regular_current:
            candidates.append((entry.pw_uid, entry.pw_name))

    if not candidates:
        fallback = "root" if current in _SERVICE_USERS else current
        return [fallback]

    candidates.sort(key=lambda item: (item[1] != current, item[0], item[1]))

    users: list[str] = []
    seen: set[str] = set()
    for _uid, name in candidates:
        if name not in seen:
            seen.add(name)
            users.append(name)

    return users or [current]


# ─── Состояние учётной записи (срок действия / блокировка / нет пароля) ──────


def _shadow_state(username: str) -> AccountState | None:
    """
    Резервный путь для root: читает /etc/shadow напрямую.
    Нужен, если утилита `passwd` в системе отсутствует (минимальные образы).
    """
    if os.geteuid() != 0:
        return None
    try:
        with open("/etc/shadow", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                parts = line.rstrip("\n").split(":")
                if len(parts) < 2 or parts[0] != username:
                    continue
                hashed = parts[1]
                if hashed in ("!", "*") or hashed.startswith("!"):
                    return "locked"
                if hashed == "":
                    return "no_password"
                # shadow: lastchg:min:max:warn:inactive:expire:flag (индексы 2..8)
                fields = parts[2:9]
                try:
                    last_change = int(fields[0]) if fields[0] else None
                    max_age = int(fields[2]) if len(fields) > 2 and fields[2] else -1
                    inactive = int(fields[4]) if len(fields) > 4 and fields[4] else -1
                except ValueError:
                    return "ok"
                today = int(time.time() // 86400)
                if last_change is not None and last_change <= 0:
                    return "password_expired"
                if (
                    last_change is not None
                    and max_age >= 0
                    and max_age < 10000
                    and last_change + max_age < today
                ):
                    if inactive >= 0 and last_change + max_age + inactive < today:
                        return "account_expired"
                    return "password_expired"
                return "ok"
    except OSError:
        return None
    return None


def _parse_int(value: str, default: int) -> int:
    """int() с запасным значением (для полей shadow, где бывает «-1»)."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_shadow_day(value: str) -> int | None:
    """
    Переводит поле даты из `passwd -S` в число дней от 1970-01-01.

    Поддерживает и `YYYY-MM-DD`, и уже числовой вид.
    """
    text = (value or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"):
        try:
            parsed = time.strptime(text, fmt)
        except ValueError:
            continue
        return int(time.mktime(parsed) // 86400)
    return None


def get_account_state(username: str) -> AccountState:
    """
    Определяет состояние пароля/учётной записи пользователя.

    Использует `passwd -S` (единый формат на всех дистрибутивах), а для root —
    резервное чтение /etc/shadow. Обычный пользователь может узнать статус
    только своей учётной записи; для чужих вернётся "unknown".
    """
    passwd_bin = shutil.which("passwd")
    if passwd_bin:
        try:
            proc = subprocess.run(
                [passwd_bin, "-S", username],
                capture_output=True,
                text=True,
                timeout=5,
                env={**os.environ, "LC_ALL": "C", "LANG": "C"},
            )
        except (OSError, subprocess.SubprocessError):
            proc = None
        if proc is not None and proc.returncode == 0:
            fields = (proc.stdout or "").split()
            if len(fields) >= 2:
                flag = fields[1].upper()
                if flag.startswith("L"):
                    return "locked"
                if flag.startswith("NP"):
                    return "no_password"
                # Формат: имя статус дата_изменения min max warn inactive.
                # shadow-utils печатает дату как YYYY-MM-DD, старые версии и
                # busybox — как число дней от эпохи. Понимаем оба варианта.
                last_change = _parse_shadow_day(fields[2]) if len(fields) > 2 else None
                max_age = _parse_int(fields[4], -1)
                inactive = _parse_int(fields[6], -1)
                if last_change is None:
                    return "ok"
                today = int(time.time() // 86400)
                # `chage -d 0` и «сменить пароль при первом входе» дают 1970-01-01.
                if last_change <= 0:
                    return "password_expired"
                if 0 <= max_age < 10000 and last_change + max_age < today:
                    if inactive >= 0 and last_change + max_age + inactive < today:
                        return "account_expired"
                    return "password_expired"
                return "ok"

    shadow = _shadow_state(username)
    return shadow if shadow is not None else "unknown"


def describe_account_state(state: AccountState, username: str) -> str:
    """Возвращает локализованное объяснение состояния учётной записи ('' для ok)."""
    if state == "password_expired":
        return tr("auth_state_password_expired", user=username)
    if state == "account_expired":
        return tr("auth_state_account_expired", user=username)
    if state == "locked":
        return tr("auth_state_locked", user=username)
    if state == "no_password":
        return tr("auth_state_no_password", user=username)
    return ""


# ─── Результат проверки пароля ───────────────────────────────────────────────


class PasswordCheck:
    """
    Результат проверки пароля вместе с причиной отказа.

    * ok=True                      — пароль верный;
    * state="invalid"              — пароль неверный;
    * state="expired"              — пароль верный, но просрочен;
    * state="account_expired"      — учётная запись истекла (chage -E);
    * state="locked"               — учётная запись заблокирована;
    * state="no_password"          — у пользователя нет пароля вообще;
    * state="unavailable"          — сломана сама подсистема PAM;
    * state="greetd_expired"/"greetd_locked" — причины, сообщённые greetd.
    """

    __slots__ = ("ok", "state", "detail", "source", "username")

    def __init__(
        self,
        ok: bool,
        state: str = "ok",
        detail: str = "",
        source: str = "",
        username: str = "",
    ) -> None:
        self.ok = ok
        self.state = state
        self.detail = detail
        self.source = source
        self.username = username

    @property
    def needs_password_change(self) -> bool:
        """True, если пароль верный, но его обязательно нужно сменить."""
        return self.state in _PASSWORD_REQUIRED_STATES

    def message(self, username: str = "") -> str:
        """
        Человекочитаемое объяснение результата.

        Для верного пароля возвращает пустую строку: сообщать нечего.
        """
        if self.ok:
            return ""
        user = username or self.username
        if self.state in ("expired", "password_expired"):
            return tr("auth_state_password_expired", user=user)
        if self.state == "account_expired":
            return tr("auth_state_account_expired", user=user)
        if self.state == "locked":
            return tr("auth_state_locked", user=user)
        if self.state == "no_password":
            return tr("auth_state_no_password", user=user)
        if self.state == "unavailable":
            return tr("auth_state_unavailable", user=user)
        if self.state == "greetd_expired":
            return tr("greetd_auth_expired")
        if self.state == "greetd_locked":
            return tr("greetd_auth_locked")
        return tr("pwd_invalid")

    def __bool__(self) -> bool:
        return self.ok

    def __eq__(self, other: object) -> bool:
        if isinstance(other, bool):
            return self.ok == other
        if isinstance(other, PasswordCheck):
            return (
                self.ok == other.ok
                and self.state == other.state
                and self.source == other.source
            )
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.ok, self.state, self.source))

    def __repr__(self) -> str:
        return (
            f"PasswordCheck(ok={self.ok!r}, state={self.state!r}, "
            f"source={self.source!r})"
        )


def _make_check(
    ok: bool,
    username: str,
    *,
    state: str = "ok",
    detail: str = "",
    source: str = "",
) -> PasswordCheck:
    return PasswordCheck(ok=ok, state=state, detail=detail, source=source, username=username)


def _failure_from_account(username: str, *, source: str, detail: str = "") -> PasswordCheck:
    """Собирает причину отказа: сначала состояние учётной записи, затем общий текст."""
    state = get_account_state(username)
    # Просроченный пароль НЕ делает неверный пароль верным: `pam_authenticate`
    # уже сказал, что пароль не совпал, и именно это нужно показать. Признак
    # просроченности появляется только на этапе pam_acct_mgmt.
    if state in _PASSWORD_REQUIRED_STATES:
        return _make_check(False, username, state="invalid", source=source, detail=detail)
    if state == "locked":
        return _make_check(False, username, state="locked", source=source, detail=detail)
    if state == "no_password":
        return _make_check(False, username, state="no_password", source=source, detail=detail)
    return _make_check(False, username, state="invalid", source=source, detail=detail)


# ─── Проверка через libpam ───────────────────────────────────────────────────


class PamMessage(ctypes.Structure):
    """struct pam_message (см. <security/pam_appl.h>)."""

    _fields_ = [("msg_style", ctypes.c_int), ("msg", ctypes.c_char_p)]


class PamResponse(ctypes.Structure):
    """struct pam_response (см. <security/pam_appl.h>)."""

    _fields_ = [("resp", ctypes.c_char_p), ("resp_retcode", ctypes.c_int)]


PamConvFunc = ctypes.CFUNCTYPE(
    ctypes.c_int,
    ctypes.c_int,
    ctypes.POINTER(ctypes.POINTER(PamMessage)),
    ctypes.POINTER(ctypes.POINTER(PamResponse)),
    ctypes.c_void_p,
)


class PamConv(ctypes.Structure):
    """struct pam_conv (см. <security/pam_appl.h>)."""

    _fields_ = [("conv", PamConvFunc), ("appdata_ptr", ctypes.c_void_p)]


class PamConversation:
    """
    Диалог с PAM: отвечает на запросы паролем и/или именем пользователя.

    Важно: libpam освобождает массив ответов и строки `resp` сама (в pam_end),
    поэтому повторно освобождать их нельзя — иначе двойное освобождение и
    падение процесса, а в худшем случае порча кучи, из-за которой «правильный»
    пароль случайно проверяется неверно.

    `answer_username=True` отдаёт имя пользователя на PAM_PROMPT_ECHO_ON
    (видимый ввод). По умолчанию ECHO_ON получает тот же секрет, потому что
    дисплей-менеджер уже знает, для кого входит.
    """

    def __init__(
        self,
        username: str,
        password: str = "",
        *,
        answer_username: bool = False,
        answers: list[str] | None = None,
        on_prompt: Callable[[int, str], None] | None = None,
        answer_fn: Callable[[int, str], str | None] | None = None,
    ) -> None:
        self.username_bytes = username.encode("utf-8", errors="replace") + b"\x00"
        self.password_bytes = password.encode("utf-8", errors="replace") + b"\x00"
        self.answer_username = answer_username
        self._answers = [a.encode("utf-8", errors="replace") + b"\x00" for a in (answers or [])]
        self._answer_index = 0
        self.on_prompt = on_prompt
        # `answer_fn(style, text)` позволяет отвечать по СМЫСЛУ запроса, а не по
        # порядку: при смене пароля PAM спрашивает «текущий», затем «новый» и
        # «повторите новый», и порядок может отличаться из-за pam_pwquality.
        self.answer_fn = answer_fn
        self._libc: ctypes.CDLL | None = None
        # ctypes требует именно CFunctionType, а не связанный метод класса.
        self._conv_func = PamConvFunc(self._callback)
        self.conv = PamConv(self._conv_func, None)

    def _libc_handle(self) -> ctypes.CDLL:
        if self._libc is None:
            c_path = ctypes.util.find_library("c")
            if not c_path:
                raise OSError("libc not found")
            libc = ctypes.CDLL(c_path)
            libc.calloc.restype = ctypes.c_void_p
            libc.calloc.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
            libc.malloc.restype = ctypes.c_void_p
            libc.malloc.argtypes = [ctypes.c_size_t]
            self._libc = libc
        return self._libc

    def _next_answer(self, style: int, text: str = "") -> bytes:
        """Выбирает полезную нагрузку для очередного запроса PAM."""
        if self.answer_fn is not None:
            try:
                decided = self.answer_fn(style, text)
            except Exception:
                decided = None
            if decided is not None:
                return decided.encode("utf-8", errors="replace") + b"\x00"
        if self._answers:
            if self._answer_index < len(self._answers):
                payload = self._answers[self._answer_index]
                self._answer_index += 1
                return payload
            return self.password_bytes
        if style == 2 and self.answer_username:  # PAM_PROMPT_ECHO_ON
            return self.username_bytes
        return self.password_bytes

    def _callback(self, n_messages, messages, p_response, _app_data) -> int:
        if n_messages <= 0:
            return PAM_CONV_ERR
        libc = self._libc_handle()
        ptr = libc.calloc(n_messages, ctypes.sizeof(PamResponse))
        if not ptr:
            return PAM_CONV_ERR
        arr = ctypes.cast(ptr, ctypes.POINTER(PamResponse))
        for i in range(n_messages):
            style = messages[i].contents.msg_style
            text = (messages[i].contents.msg or b"").decode("utf-8", "replace")
            if self.on_prompt is not None:
                try:
                    self.on_prompt(style, text)
                except Exception:
                    pass
            if style in (1, 2):  # PAM_PROMPT_ECHO_OFF / PAM_PROMPT_ECHO_ON
                payload = self._next_answer(style, text)
                c_str = libc.malloc(len(payload))
                if not c_str:
                    return PAM_CONV_ERR
                ctypes.memmove(c_str, payload, len(payload))
                arr[i].resp = ctypes.cast(c_str, ctypes.c_char_p)
                arr[i].resp_retcode = 0
        p_response[0] = arr
        return PAM_SUCCESS


class _PamHandle:
    """Минимальная обёртка над libpam через ctypes (без сторонних зависимостей)."""

    def __init__(self, username: str, password: str) -> None:
        pam_path = ctypes.util.find_library("pam")
        c_path = ctypes.util.find_library("c")
        if not pam_path or not c_path:
            raise OSError("libpam/libc not found")

        self.libpam = ctypes.CDLL(pam_path)
        libc = ctypes.CDLL(c_path)
        self.libc = libc

        # ctypes assumes C int return values unless declared; PAM functions return
        # pointers/status codes and pointer truncation can make authentication flaky.
        libpam = self.libpam
        libpam.pam_start.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.POINTER(PamConv),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        libpam.pam_start.restype = ctypes.c_int
        libpam.pam_authenticate.argtypes = [ctypes.c_void_p, ctypes.c_int]
        libpam.pam_authenticate.restype = ctypes.c_int
        libpam.pam_acct_mgmt.argtypes = [ctypes.c_void_p, ctypes.c_int]
        libpam.pam_acct_mgmt.restype = ctypes.c_int
        libpam.pam_chauthtok.argtypes = [ctypes.c_void_p, ctypes.c_int]
        libpam.pam_chauthtok.restype = ctypes.c_int
        libpam.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]
        libpam.pam_end.restype = ctypes.c_int
        libpam.pam_strerror.argtypes = [ctypes.c_void_p, ctypes.c_int]
        libpam.pam_strerror.restype = ctypes.c_char_p
        libc.calloc.restype = ctypes.c_void_p
        libc.calloc.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
        libc.malloc.restype = ctypes.c_void_p
        libc.malloc.argtypes = [ctypes.c_size_t]
        libc.free.argtypes = [ctypes.c_void_p]
        libc.free.restype = None

        self.username = username
        self.conversation = PamConversation(username, password)

    @property
    def _conv(self) -> PamConv:
        return self.conversation.conv

    def strerror(self, handle: ctypes.c_void_p | None, code: int) -> str:
        try:
            text = self.libpam.pam_strerror(handle, code)
            if text:
                return text.decode("utf-8", "replace")
        except Exception:
            pass
        return f"PAM error {code}"

    def free_all(self) -> None:
        """Совместимость: libpam сама освобождает память диалога в pam_end()."""
        return None


def _authenticate_via_pam(username: str, password: str) -> PasswordCheck | None:
    """
    Проверяет пароль через libpam.so.0 и сразу смотрит pam_acct_mgmt.

    Возвращает PasswordCheck или None, если libpam недоступна (тогда вызывающий
    код использует su).
    """
    try:
        pam = _PamHandle(username, password)
    except (OSError, AttributeError):
        return None

    service_candidates = (
        os.environ.get("PAM_SERVICE", "").strip(),
        "login",
        "system-auth",
        "passwd",
    )
    last_detail = ""
    last_code = PAM_SERVICE_ERR
    try:
        for service in service_candidates:
            if not service:
                continue
            handle = ctypes.c_void_p()
            rc = pam.libpam.pam_start(
                service.encode("utf-8"),
                username.encode("utf-8"),
                ctypes.byref(pam._conv),
                ctypes.byref(handle),
            )
            if rc != PAM_SUCCESS:
                last_code = rc
                last_detail = pam.strerror(handle, rc)
                continue
            try:
                auth_rc = pam.libpam.pam_authenticate(handle, 0)
                auth_text = pam.strerror(handle, auth_rc)
                if auth_rc != PAM_SUCCESS:
                    pam.libpam.pam_end(handle, auth_rc)
                    if auth_rc in _PAM_AUTH_FAILURES:
                        return _failure_from_account(
                            username, source="pam", detail=f"{auth_text} ({auth_rc})"
                        )
                    # Сбой самой подсистемы PAM (нет модуля, битый конфиг и т. п.).
                    last_code, last_detail = auth_rc, auth_text
                    continue

                # Пароль верный. Но учётная запись может быть просрочена /
                # заблокирована на этом этапе — именно этот случай даёт
                # «пароль неверный» в dm И по SSH одновременно.
                acct_rc = pam.libpam.pam_acct_mgmt(handle, 0)
                acct_text = pam.strerror(handle, acct_rc)
                pam.libpam.pam_end(handle, acct_rc)
                if acct_rc in _PAM_ACCT_EXPIRED_CODES:
                    state = get_account_state(username)
                    is_acct = acct_rc == PAM_ACCT_EXPIRED or state == "account_expired"
                    return _make_check(
                        False,
                        username,
                        state="account_expired" if is_acct else "expired",
                        source="pam",
                        detail=f"{acct_text} ({acct_rc})",
                    )
                if acct_rc != PAM_SUCCESS:
                    return _failure_from_account(
                        username, source="pam", detail=f"{acct_text} ({acct_rc})"
                    )
                return _make_check(True, username, source="pam")
            except Exception:
                try:
                    pam.libpam.pam_end(handle, last_code)
                except Exception:
                    pass
                return None
    finally:
        pam.free_all()

    if last_detail:
        return _make_check(
            False,
            username,
            state="unavailable",
            source="pam",
            detail=f"{last_detail} ({last_code})",
        )
    return None


def _verify_via_pam(username: str, password: str) -> bool | None:
    """
    Проверяет пароль через libpam.so.0 (PAM).
    Возвращает True/False или None если libpam недоступен.
    """
    result = _authenticate_via_pam(username, password)
    if result is None:
        return None
    return result.ok


def _verify_via_su(username: str, password: str) -> tuple[bool, str]:
    """
    Проверяет пароль через `su -c true <username>` в PTY с локалью C.
    Возвращает (успех, вывод_су).
    """
    su_bin = shutil.which("su")
    if not su_bin:
        return False, ""

    master, slave = pty.openpty()
    env = {
        "LC_ALL": "C",
        "LANG": "C",
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
    }

    try:
        proc = subprocess.Popen(
            [su_bin, "-c", "true", username],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            start_new_session=True,
            close_fds=True,
        )
    except OSError:
        os.close(master)
        os.close(slave)
        return False, ""

    os.close(slave)

    buf = b""
    sent = False
    deadline = time.monotonic() + 8.0

    try:
        while time.monotonic() < deadline:
            r, _, _ = select.select([master], [], [], 0.1)
            if r:
                try:
                    chunk = os.read(master, 1024)
                    if not chunk:
                        break
                    buf += chunk
                    # `su` prompt is localized on real consoles. Match common
                    # translations (and prompt-like text) instead of English only.
                    lowered = buf.lower()
                    prompt_seen = any(token in lowered for token in (
                        b"password", b"passphrase", "пароль".encode(), b"mot de passe",
                        b"kennwort", b"clave", b"senha", b"wachtwoord",
                    ))
                    if not sent and prompt_seen:
                        os.write(master, password.encode("utf-8") + b"\n")
                        sent = True
                except OSError:
                    break
            if proc.poll() is not None:
                break

        rc = proc.wait(timeout=3)
        return (rc == 0 and sent), buf.decode("utf-8", "replace")
    except Exception:
        try:
            proc.kill()
        except OSError:
            pass
        return False, buf.decode("utf-8", "replace")
    finally:
        try:
            os.close(master)
        except OSError:
            pass


def verify_password_result(username: str, password: str) -> PasswordCheck:
    """
    Проверяет системный пароль пользователя `username` и возвращает подробный
    результат (верный / неверный / пароль просрочен / учётка заблокирована...).
    """
    current = get_current_username()

    # Для текущего пользователя или от имени root проверяем через PAM,
    # чтобы su не пропускал проверку по pam_rootok / совпадению UID.
    if username == current or os.geteuid() == 0:
        pam_result = _authenticate_via_pam(username, password)
        if pam_result is not None:
            return pam_result

    # Для переключения на другого пользователя от обычного UID используем su.
    ok, output = _verify_via_su(username, password)
    if ok:
        return _make_check(True, username, source="su")

    lowered = output.lower()
    if "expired" in lowered or "просроч" in lowered or "устарел" in lowered:
        state = get_account_state(username)
        return _make_check(
            False,
            username,
            state="account_expired" if state == "account_expired" else "expired",
            source="su",
            detail=output.strip()[:400],
        )
    if "locked" in lowered or "заблокир" in lowered:
        return _make_check(False, username, state="locked", source="su", detail=output.strip()[:400])

    return _failure_from_account(username, source="su", detail=output.strip()[:400])


def verify_password(username: str, password: str) -> bool:
    """
    Проверяет системный пароль пользователя `username`.

    Совместимый со старым кодом вариант: только True/False. Если нужна причина
    отказа — используйте verify_password_result().
    """
    return verify_password_result(username, password).ok
