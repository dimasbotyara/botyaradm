"""
updater.py — Проверка и установка обновлений botyaradm через git pull.

Важно: модуль НИКОГДА не выходит в интернет автоматически.
Сетевая проверка и `git pull` выполняются только при явном вызове
`run_git_update()` по нажатию кнопки пользователем в меню настроек.
"""

import os
import shutil
import socket
import subprocess
from pathlib import Path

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


def run_git_update(repo_dir: Path | None = None, timeout: int = 30) -> tuple[bool, str]:
    """
    Проверяет наличие .git, команды git, интернета и выполняет `git pull --ff-only`.

    Returns:
        (success, message) — понятный статус для отображения в TUI.
    """
    target = repo_dir or APP_DIR

    if not is_git_repo(target):
        return (
            False,
            "Папка запуска не является git-репозиторием (.git не найден).",
        )

    if shutil.which("git") is None:
        return (False, "Команда git не установлена в системе.")

    if not check_internet():
        return (False, "Нет подключения к интернету.")

    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["LC_ALL"] = "C"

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
        return (False, "Превышено время ожидания ответа от сервера (git pull).")
    except OSError as exc:
        return (False, f"Не удалось запустить git: {exc}")

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()

    if proc.returncode != 0:
        err_line = stderr.splitlines()[0] if stderr else "неизвестная ошибка git pull"
        return (False, f"Ошибка git pull: {err_line}")

    if "Already up to date." in stdout or "Already up-to-date." in stdout:
        return (True, "Уже установлена последняя версия botyaradm.")

    summary = stdout.splitlines()[-1] if stdout else "Обновления загружены."
    return (
        True,
        f"Обновление установлено ({summary}). Перезапусти botyaradm для применения.",
    )
