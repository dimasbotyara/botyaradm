"""
history.py — Управление историей запусков.
Хранит JSON с данными о том, когда и сколько раз
запускалась каждая DE/WM. Используется для сортировки.
"""

import json
import time
from pathlib import Path
from typing import Any

from config import BOTYARADM_DIR, HISTORY_FILE, USER_HISTORY_FILE, atomic_write_text


def _ensure_dir() -> None:
    """Создаёт директорию конфигурации если не существует."""
    BOTYARADM_DIR.mkdir(parents=True, exist_ok=True)


def _load_raw() -> dict[str, Any]:
    """
    Загружает сырые данные из history.json.
    Возвращает пустой dict если файл не существует или повреждён.
    """
    if not HISTORY_FILE.exists():
        return {}

    try:
        text = HISTORY_FILE.read_text(encoding="utf-8")
        data = json.loads(text)
        if isinstance(data, dict):
            return data
        return {}
    except (json.JSONDecodeError, OSError, ValueError):
        # Файл повреждён — начинаем с чистого листа
        return {}


def _save_raw(data: dict[str, Any]) -> None:
    """Сохраняет данные в history.json атомарно."""
    atomic_write_text(
        HISTORY_FILE,
        json.dumps(data, indent=2, ensure_ascii=False),
    )


def record_launch(exec_cmd: str, display_name: str) -> None:
    """
    Записывает факт запуска DE/WM.

    Args:
        exec_cmd: Команда запуска (ключ).
        display_name: Человеко-читаемое название.
    """
    data = _load_raw()

    if exec_cmd not in data:
        data[exec_cmd] = {
            "name": display_name,
            "count": 0,
            "last_used": 0,
        }

    data[exec_cmd]["name"] = display_name
    data[exec_cmd]["count"] = data[exec_cmd].get("count", 0) + 1
    data[exec_cmd]["last_used"] = time.time()

    _save_raw(data)


def get_last_used() -> str | None:
    """
    Возвращает exec_cmd последней запущенной DE/WM.
    None если истории нет.
    """
    data = _load_raw()
    if not data:
        return None

    # Находим запись с максимальным last_used
    best_cmd = None
    best_time = 0.0

    for cmd, info in data.items():
        if not isinstance(info, dict):
            continue
        try:
            t = float(info.get("last_used", 0))
        except (TypeError, ValueError):
            continue
        if t > best_time:
            best_time = t
            best_cmd = cmd

    return best_cmd


def sort_sessions(
    sessions: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    """
    Сортирует список сессий: чаще/недавно использованные — выше.

    Args:
        sessions: Список кортежей (display_name, exec_cmd).

    Returns:
        Отсортированный список в том же формате.
    """
    data = _load_raw()

    def sort_key(item: tuple[str, str]) -> tuple[float, int]:
        """Сортируем по last_used (убывание), потом по count (убывание)."""
        _name, cmd = item
        info = data.get(cmd, {})
        if not isinstance(info, dict):
            info = {}
        try:
            last = float(info.get("last_used", 0))
        except (TypeError, ValueError):
            last = 0.0
        try:
            count = int(info.get("count", 0))
        except (TypeError, ValueError):
            count = 0
        # Отрицательные значения потому что sort по возрастанию,
        # а нам нужно убывание
        return (-last, -count)

    return sorted(sessions, key=sort_key)


# ─── История пользователей ────────────────────────────────────────────────────
# Список пользователей на экране входа сортируется так же, как список DE/WM:
# тот, под кем входили последним, оказывается сверху. Для этого храним
# отдельный маленький файл users.json (history.json трогать нельзя: он
# используется для сортировки сессий и для маркера «последняя сессия»).


def _load_user_history() -> dict[str, Any]:
    """Загружает users.json (имя пользователя → {count, last_used})."""
    try:
        with USER_HISTORY_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    # Отбрасываем мусор от старых/битых файлов.
    return {
        str(name): info
        for name, info in data.items()
        if isinstance(info, dict) and isinstance(name, str)
    }


def _save_user_history(data: dict[str, Any]) -> None:
    """Сохраняет users.json атомарно."""
    atomic_write_text(
        USER_HISTORY_FILE,
        json.dumps(data, indent=2, ensure_ascii=False),
    )


def record_user_login(username: str) -> None:
    """
    Запоминает, что под этим пользователем вошли (для сортировки списка).

    Вызывается из launcher.py перед стартом сессии; ошибки записи молча
    игнорируются — сортировка не стоит того, чтобы ломать вход.
    """
    name = (username or "").strip()
    if not name:
        return
    try:
        data = _load_user_history()
        info = data.get(name, {})
        info["count"] = int(info.get("count", 0)) + 1
        info["last_used"] = time.time()
        data[name] = info
        _save_user_history(data)
    except (OSError, TypeError, ValueError):
        pass


def get_last_user() -> str | None:
    """Возвращает имя последнего пользователя, под которым входили."""
    data = _load_user_history()
    best_name: str | None = None
    best_time = 0.0
    for name, info in data.items():
        try:
            last = float(info.get("last_used", 0))
        except (TypeError, ValueError):
            continue
        if last > best_time:
            best_time, best_name = last, name
    return best_name


def sort_users(users: list[str]) -> list[str]:
    """
    Сортирует пользователей: недавно использованные — сверху.

    Порядок как у сессий: сначала по времени последнего входа (убывание),
    затем по количеству входов (убывание). Пользователи без истории
    сохраняют исходный (алфавитный) порядок — sorted() стабилен.
    """
    data = _load_user_history()

    def sort_key(name: str) -> tuple[float, int]:
        info = data.get(name, {})
        try:
            last = float(info.get("last_used", 0))
        except (TypeError, ValueError):
            last = 0.0
        try:
            count = int(info.get("count", 0))
        except (TypeError, ValueError):
            count = 0
        return (-last, -count)

    return sorted(users, key=sort_key)


def forget_user_history(username: str | None = None) -> None:
    """
    Очищает историю пользователей (всю или одного).

    Нужно, чтобы список снова стал алфавитным, если пользователя удалили
    или он больше не нужен.
    """
    try:
        if username is None:
            _save_user_history({})
            return
        data = _load_user_history()
        data.pop(username, None)
        _save_user_history(data)
    except OSError:
        pass
