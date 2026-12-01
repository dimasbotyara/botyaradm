"""
password_change.py — смена системного пароля, если он просрочен.

Почему это важно.

`pam_unix` различает два разных исхода проверки пароля:

  • `pam_authenticate` — «пароль совпал?». Для просроченного пароля он
    возвращает УСПЕХ: пароль ведь верный.
  • `pam_acct_mgmt` — «можно ли пускать с этой учёткой?». Вот здесь
    просроченный пароль даёт `PAM_NEW_AUTHTOK_REQD` (12), и вход
    отклоняется.

Именно отсюда берётся загадка «пароль правильный, но не пускает — ни в
дисплей-менеджере, ни по SSH». Проверено на живом sshd: при `chage -d 0`
и верном пароле SSH отвечает «You are required to change your password
immediately» и рвёт соединение, потому что сменить пароль по SSH без TTY
нельзя. Дисплей-менеджеры (greetd, sddm, gdm) в такой ситуации обязаны
провести смену пароля через `pam_chauthtok`, и только botyaradm умеет
сделать это прямо на экране входа.

Поэтому после успешной проверки пароля мы смотрим на состояние учётной
записи (`chage -l` / `passwd -S`) и, если пароль просрочен, предлагаем
сменить его здесь же — через тот же PAM-стек, что и у системы.
"""

from __future__ import annotations

import ctypes
import os
import pwd
import shutil
import subprocess
import time

from auth import (
    PAM_AUTH_ERR,
    PAM_AUTHTOK_ERR,
    PAM_SUCCESS,
    PamConversation,
    PasswordCheck,
    _PamHandle,
    get_account_state,
    verify_password_result,
)
from i18n import tr

# PAM_CHANGE_EXPIRED_AUTHTOK — «менять только просроченный пароль»
# (libpam/include/security/_pam_types.h: 0x0020; ровно этот флаг использует
# greetd в session/worker.rs). ВНИМАНИЕ: 0x0004 — это PAM_DELETE_CRED, с ним
# pam_unix считает вызывающего root'ом и не спрашивает текущий пароль вообще.
PAM_CHANGE_EXPIRED_AUTHTOK = 0x0020


_EXPIRED_STATES = ("password_expired", "account_expired")


class PasswordChangeError(Exception):
    """Смена пароля не удалась; сообщение готово к показу пользователю."""


def _old_password_is_valid(username: str, old_password: str) -> bool:
    """
    Проверяет текущий пароль перед сменой.

    `pam_authenticate` сверяет только сам пароль (хэш), поэтому он — единственный
    честный источник ответа «текущий пароль верный?». Для просроченного пароля
    он как раз возвращает успех; состояние учётной записи проверяется отдельно
    в pam_acct_mgmt, которым здесь мы специально не пользуемся.
    """
    # Быстрый и самый частый случай: пользователь меняет свой пароль, и мы
    # уже знаем, что он верный (экран входа проверил его до запуска смены).
    if username == _current_user() and _verified_successfully(old_password):
        return True
    try:
        check = verify_password_result(username, old_password)
    except Exception:
        return False
    return check.ok or check.state in ("expired", "account_expired")


# Пароли, которые только что успешно проверил сам botyaradm (в памяти,
# никогда не пишутся на диск). Нужно, чтобы не проверять пароль второй раз
# и не дёргать `su`-фолбэк, который для обычного пользователя может
# задержать экран смены пароля на секунды.
_RECENT_VERIFIED: list[tuple[str, str]] = []
_RECENT_LIMIT = 4


def remember_verified(username: str, password: str) -> None:
    """Запоминает успешно проверенный пароль (только для своей учётки)."""
    if not username or not password:
        return
    _RECENT_VERIFIED.append((username, password))
    del _RECENT_VERIFIED[:-_RECENT_LIMIT]


def _verified_successfully(password: str) -> bool:
    return any(pw == password for _user, pw in _RECENT_VERIFIED)


def _pam_change_password(username: str, old_password: str, new_password: str) -> tuple[bool, str]:
    """
    Меняет пароль через `pam_chauthtok` (сервис `passwd`).

    Возвращает (успех, текст_ошибки). Бросает OSError, если libpam недоступна —
    тогда вызывающий код пробует `passwd(1)`.
    """
    pam = _PamHandle(username, old_password)
    prompts: list[str] = []

    def _on_prompt(_style: int, text: str) -> None:
        if text:
            prompts.append(text)

    def _answer(_style: int, text: str) -> str | None:
        lowered = (text or "").lower()
        # «Текущий/старый пароль» против «новый/повторите новый».
        if any(k in lowered for k in ("current", "existing", "old", "текущ", "стар")):
            return old_password
        if any(k in lowered for k in ("retype", "again", "repeat", "повтор", "ещё раз", "еще раз")):
            return new_password
        if any(k in lowered for k in ("new", "нов")):
            return new_password
        return None

    conversation = PamConversation(
        username,
        old_password,
        on_prompt=_on_prompt,
        answer_fn=_answer,
        # Порядок ответов — резерв, если текст запроса не распознан:
        # «текущий» → «новый» → «повторите новый».
        answers=[old_password, new_password, new_password, new_password],
    )

    # pam_unix с PAM_CHANGE_EXPIRED_AUTHTOK отказывается менять НЕпросроченный
    # пароль («Your password is not expired»), поэтому флаг ставим только когда
    # он действительно нужен.
    state = get_account_state(username)
    flags = PAM_CHANGE_EXPIRED_AUTHTOK if state in _EXPIRED_STATES else 0

    handle = ctypes.c_void_p()
    rc = pam.libpam.pam_start(
        b"passwd",
        username.encode("utf-8"),
        ctypes.byref(conversation.conv),
        ctypes.byref(handle),
    )
    if rc != PAM_SUCCESS:
        return False, pam.strerror(handle, rc)
    try:
        rc = pam.libpam.pam_chauthtok(handle, flags)
        detail = pam.strerror(handle, rc)
        pam.libpam.pam_end(handle, rc)
        if rc == PAM_SUCCESS:
            return True, ""
        if rc == PAM_AUTH_ERR:
            return False, tr("pwd_change_wrong_old")
        if rc == PAM_AUTHTOK_ERR:
            # pam_unix так же сообщает «пароль не просрочен» — уточняем по тексту.
            joined = " ".join(prompts).lower()
            if "not expired" in joined or "не просроч" in joined:
                return False, tr("pwd_change_not_expired")
            return False, tr("pwd_change_weak")
        return False, detail
    except Exception as exc:  # pragma: no cover - защита от неожиданных сбоев ctypes
        try:
            pam.libpam.pam_end(handle, PAM_AUTHTOK_ERR)
        except Exception:
            pass
        return False, str(exc)


def _change_via_passwd_command(username: str, old_password: str, new_password: str) -> str:
    """
    Резервный путь: `passwd` в PTY (нужен root или своя учётная запись).

    Используется, только если libpam недоступна. Пароли пишутся в псевдо-
    терминал, а не в аргументы командной строки, чтобы не светить их в `ps`.
    """
    passwd_bin = shutil.which("passwd")
    if not passwd_bin:
        return tr("pwd_change_no_tool")

    import pty
    import select

    master, slave = pty.openpty()
    env = {
        "LC_ALL": "C",
        "LANG": "C",
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
    }
    try:
        proc = subprocess.Popen(
            [passwd_bin, username],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        os.close(master)
        os.close(slave)
        return str(exc)
    os.close(slave)

    buf = b""
    sent_new = 0
    deadline = time.monotonic() + 20.0
    try:
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            ready, _, _ = select.select([master], [], [], 0.1)
            if not ready:
                continue
            try:
                chunk = os.read(master, 1024)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            lowered = buf.lower()
            if b"current" in lowered or "текущ" in buf.decode("utf-8", "replace"):
                os.write(master, old_password.encode() + b"\n")
                buf = b""
            elif (
                b"new password" in lowered
                or b"retype" in lowered
                or "нов" in buf.decode("utf-8", "replace")
            ):
                os.write(master, new_password.encode() + b"\n")
                sent_new += 1
                buf = b""
                if sent_new >= 2:
                    break
        rc = proc.wait(timeout=5)
        if rc == 0:
            return ""
        text = buf.decode("utf-8", "replace").strip()
        return text.splitlines()[-1] if text else tr("pwd_change_failed", err=f"exit {rc}")
    except Exception as exc:
        try:
            proc.kill()
        except OSError:
            pass
        return str(exc)
    finally:
        try:
            os.close(master)
        except OSError:
            pass


def change_password(username: str, old_password: str, new_password: str) -> tuple[bool, str]:
    """
    Меняет системный пароль пользователя.

    Основной путь — `pam_chauthtok` того же PAM-стека, что использует система
    (pam_unix + pam_pwquality/pam_cracklib). Резерв — утилита `passwd`.
    Возвращает (успех, текст_ошибки).
    """
    # Чужой пароль обычный пользователь менять не может: PAM (unix_chkpwd)
    # проверяет только свою учётную запись. В режиме greetd botyaradm работает
    # от имени пользователя greeter, поэтому понятного объяснения требует
    # именно этот случай — иначе PAM вернёт «пароль слишком простой», что
    # сбивает с толку.
    if os.geteuid() != 0 and username != _current_user():
        return False, tr("pwd_change_denied_other_user")

    # Пустой пароль разрешён (и иногда нужен): система сама решит, можно ли
    # его установить, а pam_unix/pam_pwquality вернёт внятную ошибку.
    if new_password == old_password:
        return False, tr("pwd_change_same")

    # Текущий пароль обязан быть верным. PAM_CHANGE_EXPIRED_AUTHTOK специально
    # не спрашивает старый пароль (иначе просроченный вход не починить), и
    # ровно поэтому смена без этой проверки принимала ЛЮБОЙ «текущий» пароль.
    if not _old_password_is_valid(username, old_password):
        return False, tr("pwd_change_wrong_old")

    try:
        ok, err = _pam_change_password(username, old_password, new_password)
    except OSError:
        fallback = _change_via_passwd_command(username, old_password, new_password)
        return (True, "") if not fallback else (False, fallback)
    if ok:
        return True, ""
    # PAM-путь мог не сработать из-за прав (обычный пользователь, чужой аккаунт) —
    # пробуем `passwd`, если он вообще может помочь.
    if os.geteuid() == 0 or username == _current_user():
        fallback = _change_via_passwd_command(username, old_password, new_password)
        if not fallback:
            return True, ""
    return False, err


def _current_user() -> str:
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        return os.environ.get("USER", "")


def password_needs_change(username: str) -> bool:
    """True, если учётная запись требует смены пароля (срок истёк или истекает)."""
    return get_account_state(username) in ("password_expired", "account_expired")


def verify_and_maybe_fix(
    username: str,
    password: str,
    result: PasswordCheck | None = None,
) -> PasswordCheck:
    """
    Проверяет пароль и, если он просрочен, оставляет причину в результате.

    Никакого ввода здесь нет: экранные формы сами решают, предлагать ли
    смену. Функция нужна, чтобы после успешного pam_authenticate не потерять
    информацию «пароль верный, но вход всё равно не пустят».
    """
    check = result if result is not None else verify_password_result(username, password)
    if check.ok and password_needs_change(username):
        state = get_account_state(username)
        return PasswordCheck(
            False,
            state="account_expired" if state == "account_expired" else "expired",
            source=check.source,
            username=username,
        )
    return check
