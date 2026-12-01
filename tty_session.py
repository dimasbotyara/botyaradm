"""
tty_session.py — «Продолжить в TTY» и выход с экрана входа в настоящую консоль.

Почему это отдельный модуль.

В режиме greetd процесс гриттера живёт в PAM-сессии пользователя `greeter`
на VT дисплей-менеджера (tty1). У этой сессии нет ни TTY, ни оболочки: если
просто завершиться, greetd перезапустит гриттер — и пользователь снова
увидит тот же экран (и ту же форму пароля после Esc). А если запустить
`/bin/bash` прямо в процессе гриттера, это будет шелл пользователя greeter,
а не того, кто входит.

Правильный путь ровно один — создать НОВУЮ PAM-сессию для выбранного
пользователя через greetd (`create_session` → `start_session` с оболочкой
входа). Тогда:
  • пароль проверяется тем же PAM-стеком, что и для DE/WM;
  • systemd-logind регистрирует сессию на нужном VT (pam_systemd);
  • после `exit` в оболочке greetd сам возвращает экран входа.

Esc на экране входа ведёт себя так же, как пункт «Продолжить в TTY»:
сначала пробуем переключиться на свободный VT (tty2…), а если ядро не даёт —
объясняем, что происходит, вместо повторной отрисовки формы пароля.
"""

from __future__ import annotations

import os
import sys

from config import TTY_OPTION_EXEC
from greetd_ipc import GreetdAuthSession, GreetdError
from i18n import tr
from launcher import launch_greetd
from tui_utils import clear_terminal
from vt_utils import (
    current_vt_number,
    is_linux_vt,
    pick_tty_target,
    switch_to_vt,
    wait_vt_active,
)


def _is_greetd_session_ready(session: GreetdAuthSession | None) -> bool:
    return session is not None and session.state == "ready"


def _ensure_greetd_session(
    session: GreetdAuthSession,
    username: str,
    password: str | None = None,
) -> str:
    """
    Гарантирует, что PAM-сессия greetd готова к `start_session`.

    Возвращает состояние ("ready" при успехе). Если сессия потеряна
    («no session under configuration» — типичный случай после Esc или после
    неудачной попытки), сессия пересоздаётся; при необходимости пароль
    запрашивается ещё раз тем же экраном, что и раньше.
    """
    if session.state == "ready":
        return "ready"

    state = session.begin(username)
    if state == "ready":
        return state
    if not password:
        return state

    # Пароль уже спрашивали — отправляем его в свежую PAM-сессию без
    # повторного экрана ввода.
    if state in ("prompt_secret", "prompt_visible"):
        return session.submit(password)
    return state


def open_tty_session(
    greetd_session: GreetdAuthSession | None,
    username: str,
    password: str | None = None,
    display_name: str | None = None,
) -> tuple[bool, str]:
    """
    Открывает настоящую консоль (login-shell) для `username`.

    Возвращает (True, "") когда управление передано оболочке (вызывающий код
    должен немедленно завершиться) либо (False, причина).
    """
    had_session = _is_greetd_session_ready(greetd_session)
    state = _ensure_greetd_session(greetd_session, username, password) if greetd_session else "idle"

    if greetd_session is not None and state == "ready":
        label = display_name or tr("tty_session_name")
        ok, err = launch_greetd(
            greetd_session,
            TTY_OPTION_EXEC,
            label,
            username=username,
        )
        if ok:
            return True, ""
        # Сессию могло «снести» ошибкой — один раз пробуем пересоздать.
        if not had_session:
            return False, err
        try:
            if greetd_session.begin(username) == "ready":
                ok, err = launch_greetd(
                    greetd_session,
                    TTY_OPTION_EXEC,
                    label,
                    username=username,
                )
                if ok:
                    return True, ""
        except GreetdError:
            pass
        return False, err

    if greetd_session is not None:
        if state in ("prompt_secret", "prompt_visible"):
            # greetd готов открыть сессию, но просит пароль. Нажатие Esc не
            # означает «спроси пароль ещё раз» — вместо повторной формы
            # объясняем, как перейти в консоль руками.
            return False, tr("tty_manual_hint", vt=pick_tty_target(current_vt_number()) or 2)
        return False, greetd_session.failure_message()

    # Автономный режим (без greetd): обычная оболочка в текущем терминале.
    shell = os.environ.get("SHELL") or "/bin/sh"
    clear_terminal()
    try:
        os.execvp(shell, [shell, "-l"])
    except OSError as exc:
        return False, tr("tty_exec_failed", shell=shell, err=exc)
    return True, ""


def leave_greeter_to_tty(
    greetd_session: GreetdAuthSession | None,
    username: str,
    password: str | None = None,
) -> tuple[bool, str]:
    """
    Выход с экрана входа «в TTY» (клавиша Esc / пункт меню / [q]).

    1. Пробуем переключить консоль на свободный VT (tty2…). Там уже работает
       getty, и пользователь увидит обычное приглашение входа.
    2. Если переключиться не удалось (нет прав, VT нет вовсе) — открываем
       login-shell через greetd (см. open_tty_session).

    Возвращает (True, "") если приложение должно завершиться, либо
    (False, объяснение) — когда выходить некуда и нужно остаться на экране.
    """
    target = pick_tty_target(current_vt_number())
    if target is not None and is_linux_vt():
        if switch_to_vt(target):
            if wait_vt_active(target, timeout=1.5):
                # Ядро переключилось: гриттер остаётся жить на своём VT,
                # greetd при возврате покажет экран входа заново.
                return True, ""
            # ioctl принят, но переключения не случилось — например, VT
            # перехвачен графической сессией.
            return False, tr("tty_switch_blocked", vt=target)

    if greetd_session is not None:
        ok, err = open_tty_session(greetd_session, username, password)
        if ok:
            return True, ""
        if err:
            return False, err
    # Ни VT, ни login-shell: говорим, что нажать, а не показываем ту же форму.
    return False, tr("tty_manual_hint", vt=target or 2)


def explain_greeter_exit(target: str = "tty2") -> None:
    """
    Объясняет, как выйти в настоящий TTY, если автоматически не вышло.

    Печатается прямо на VT дисплей-менеджера, поэтому текст короткий и без
    цветов: пользователь должен успеть прочитать его до перезапуска гриттера.
    """
    try:
        sys.stdout.write("\n" + tr("tty_manual_hint", vt=target) + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass
