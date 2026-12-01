#!/usr/bin/env python3
"""
pam_nopasswd.py — PAM-помощник для «входа без пароля» в режиме greetd.

Зачем это нужно
───────────────
В режиме greetd пароль спрашивает не сам botyaradm, а демон greetd: он
всегда создаёт PAM-сессию (`create_session`) и запускает `pam_authenticate`
для выбранного пользователя. Поэтому настройка «Запрашивать пароль при
входе» = выкл. ничего не меняла: экран ввода пароля рисовал greetd, а
botyaradm мог лишь добавить к нему ещё одну проверку.

Единственный способ убрать этот запрос — сделать так, чтобы PAM сам
разрешил вход без пароля. Для этого greetd-install.sh добавляет в
/etc/pam.d/greetd одну строку В САМОМ НАЧАЛЕ стека `auth`:

    auth  sufficient  pam_exec.so quiet /usr/bin/python3 <install>/pam_nopasswd.py

`sufficient` + код возврата 0 означает «аутентификация уже успешна, дальше
не идём» — pam_unix просто не успевает попросить пароль. Если этот скрипт
возвращает 1, PAM продолжает обычную проверку пароля, то есть поведение
полностью совместимо с прежним.

Что проверяет скрипт
────────────────────
1. Вызов пришёл именно от greetd (`PAM_SERVICE`), а не от sshd/sudo/login.
2. В настройках botyaradm «Запрашивать пароль при входе» выключено
   (ключ `require_password` присутствует и равен false).
3. Пользователь не root и входит в группу `botyaradm-nopasswd`
   (её наполняет только root — при установке/обновлении).

Пункт 3 — защита от эскалации прав. Файл настроек /var/lib/botyaradm/
settings.json доступен на запись пользователю greeter и обычным
пользователям (так устроена общая конфигурация проекта). Без проверки
группы любой локальный пользователь мог бы выключить пароль и войти в
дисплей-менеджере root'ом. С группой этого не выйдет: членство в ней
меняет только root.

Скрипт запускается от root через pam_exec.so, поэтому он намеренно
написан максимально «тупым»: только stdlib, без импорта модулей проекта
(они могут быть недоступны для root из-за прав) и с немедленным выходом
по любому подозрению.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

#: Группа, членам которой разрешён вход в дисплей-менеджере без пароля.
NOPASSWD_GROUP = "botyaradm-nopasswd"

#: PAM-сервисы, для которых разрешён «беспарольный» вход.
ALLOWED_SERVICES = ("greetd",)

#: Пути к настройкам botyaradm (первый существующий и используется).
SETTINGS_CANDIDATES = (
    Path("/var/lib/botyaradm/settings.json"),
)

#: Для отладки: файл, куда пишется причина решения (если существует).
DEBUG_LOG = Path("/var/log/botyaradm-pam.log")


def _settings_path() -> Path | None:
    """Ищет файл настроек botyaradm."""
    override = os.environ.get("BOTYARADM_SETTINGS", "").strip()
    if override:
        candidate = Path(override)
        return candidate if candidate.is_file() else None
    for candidate in SETTINGS_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def _password_required(settings_file: Path) -> bool:
    """
    Читает настройку «Запрашивать пароль при входе».

    Возвращает True (спрашивать пароль), если файла нет, он битый или ключ
    отсутствует: «не смог прочитать настройку» никогда не должно означать
    «пускать без пароля».
    """
    try:
        raw = settings_file.read_text(encoding="utf-8", errors="replace")
        data = json.loads(raw)
    except (OSError, ValueError):
        return True
    if not isinstance(data, dict):
        return True
    if "require_password" not in data:
        return True
    return data.get("require_password") is not False


def _user_in_group(user: str, group: str) -> bool:
    """Проверяет членство пользователя в группе (по /etc/group)."""
    try:
        import grp
        import pwd

        try:
            gid = grp.getgrnam(group).gr_gid
        except KeyError:
            return False
        entry = pwd.getpwnam(user)
        if entry.pw_gid == gid:
            return True
        return user in grp.getgrgid(gid).gr_mem
    except (KeyError, ImportError, OSError):
        return False


def _is_root(user: str) -> bool:
    """root без пароля в дисплей-менеджере не пускаем никогда."""
    try:
        import pwd

        return pwd.getpwnam(user).pw_uid == 0
    except (KeyError, ImportError, OSError):
        return True


def _log(reason: str) -> None:
    """Пишет причину решения в лог (best-effort, только если файл есть)."""
    if not DEBUG_LOG.exists():
        return
    try:
        with DEBUG_LOG.open("a", encoding="utf-8") as handle:
            handle.write(
                f"{sys.argv[0]}: user={os.environ.get('PAM_USER', '?')} "
                f"service={os.environ.get('PAM_SERVICE', '?')} -> {reason}\n"
            )
    except OSError:
        pass


def allow_passwordless(env: dict[str, str] | None = None, settings_file: Path | None = None) -> bool:
    """
    Решает, можно ли пустить пользователя без пароля.

    Вынесено в отдельную функцию, чтобы это можно было протестировать
    без запуска через PAM.
    """
    env = os.environ if env is None else env
    service = (env.get("PAM_SERVICE") or "").strip()
    user = (env.get("PAM_USER") or "").strip()

    if not user:
        return False
    if service and service not in ALLOWED_SERVICES:
        # Вызов пришёл не от greetd (например, sshd) — никогда не вмешиваемся.
        return False
    if _is_root(user):
        return False
    if not _user_in_group(user, NOPASSWD_GROUP):
        return False

    path = settings_file or _settings_path()
    if path is None:
        return False
    return not _password_required(path)


def main() -> int:
    """Точка входа для pam_exec.so: 0 — пропустить без пароля, 1 — спросить."""
    allowed = allow_passwordless()
    _log("passwordless" if allowed else "password required")
    return 0 if allowed else 1


if __name__ == "__main__":
    sys.exit(main())
