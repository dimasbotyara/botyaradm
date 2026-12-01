"""
updater.py — Проверка и установка обновлений botyaradm через git pull.

Важно: модуль НИКОГДА не выходит в интернет автоматически.
Сетевая проверка и `git pull` выполняются только при явном вызове
`run_git_update()` по нажатию кнопки пользователем в меню настроек.

После успешного обновления (когда HEAD действительно изменился)
botyaradm автоматически перезапускается через `restart_app()` (os.execv),
чтобы новый код применился сразу, без ручного перезапуска.
"""

import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from i18n import tr

# Папка запуска botyaradm (где лежат .py файлы)
APP_DIR = Path(__file__).resolve().parent


def is_git_repo(repo_dir: Path | None = None) -> bool:
    """
    Проверяет наличие .git (папки или файла worktree/submodule) в папке запуска.
    Не обращается к сети и не запускает внешние процессы.
    """
    target = repo_dir or APP_DIR
    git_path = target / ".git"
    return git_path.is_dir() or git_path.is_file()


def check_internet(timeout: float = 3.0) -> bool:
    """
    Проверяет наличие интернет-соединения.
    Вызывается только вручную при нажатии кнопки обновления.
    """
    endpoints = [
        ("github.com", 443),
        ("1.1.1.1", 53),
    ]
    for host, port in endpoints:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def _git_head(target: Path, env: dict[str, str]) -> str | None:
    """Возвращает текущий commit HEAD (или None, если git не ответил)."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(target),
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    return (proc.stdout or "").strip() or None


def system_setup_note() -> str:
    """
    Напоминание, что часть настроек живёт вне репозитория и требует root.

    `git pull` обновляет только Python-код. PAM-хук «вход без пароля» и группа
    botyaradm-nopasswd лежат в /etc — их ставит greetd-install.sh. Без этого
    настройка «Запрашивать пароль при входе» в режиме greetd работать не будет,
    и человек решит, что обновление не помогло.
    """
    try:
        from pathlib import Path

        pam_file = Path("/etc/pam.d/greetd")
        hooked = pam_file.is_file() and "pam_nopasswd.py" in pam_file.read_text(
            encoding="utf-8", errors="replace"
        )
    except Exception:
        # Не смогли проверить — не пугаем пользователя лишний раз.
        return ""
    if hooked:
        return ""
    return tr("upd_system_setup_needed")


def run_git_update(
    repo_dir: Path | None = None,
    timeout: int = 30,
) -> tuple[bool, str, bool]:
    """
    Проверяет наличие .git, команды git, интернета и выполняет `git pull --ff-only`.

    Returns:
        (success, message, changed) — понятный статус для отображения в TUI.
        changed=True означает, что обновление реально изменило файлы
        (HEAD сдвинулся) и требуется перезапуск для применения нового кода.
    """
    target = repo_dir or APP_DIR

    if not is_git_repo(target):
        return (False, tr("upd_not_git"), False)

    if shutil.which("git") is None:
        return (False, tr("upd_no_git_cmd"), False)

    if not check_internet():
        return (False, tr("upd_no_net"), False)

    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["LC_ALL"] = "C"

    head_before = _git_head(target, env)

    try:
        proc = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=str(target),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return (False, tr("upd_timeout"), False)
    except OSError as exc:
        return (False, tr("upd_run_err", err=exc), False)

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()

    if proc.returncode != 0:
        err_line = stderr.splitlines()[0] if stderr else tr("upd_unknown_err")
        return (False, tr("upd_pull_err", err=err_line), False)

    head_after = _git_head(target, env)
    changed = (
        head_before is not None
        and head_after is not None
        and head_before != head_after
    )

    if not changed:
        return (True, tr("upd_up_to_date"), False)

    summary = stdout.splitlines()[-1] if stdout else tr("upd_downloaded")
    message = tr("upd_installed", summary=summary)
    note = system_setup_note()
    if note:
        message = f"{message}\n{note}"
    return (True, message, True)


def restart_app() -> bool:
    """
    Перезапускает botyaradm, заменяя текущий процесс через os.execv.

    Вызывается ПОСЛЕ выхода из curses и очистки терминала. Флаги мастера
    (--setup/--wizard) не пробрасываются, чтобы после обновления открылось
    обычное главное меню, а не мастер настройки заново.

    Returns:
        False, если перезапуск не удался (процесс остаётся работать).
    """
    script = APP_DIR / "main.py"
    args = [a for a in sys.argv[1:] if a not in ("--setup", "--wizard")]
    try:
        os.execv(sys.executable, [sys.executable, str(script)] + args)
    except OSError:
        return False
    return True  # недостижимо при успешном execv
