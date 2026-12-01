"""
uninstaller.py — Полное удаление botyaradm (--uninstall).

Поддерживает:
  - Автообнаружение всех способов установки:
      * greetd (/etc/greetd/config.toml, /var/lib/botyaradm, polkit-правило)
      * systemd-сервис (/etc/systemd/system/botyaradm.service)
      * автологин getty@tty1 (/etc/systemd/system/getty@tty1.service.d/*.conf)
      * профили оболочек (fish, bash, zsh) и временный ~/.xinitrc.botyaradm
      * CLI-обёртка /usr/local/bin/botyaradm
      * папки /opt/botyaradm, ~/.config/botyaradm, /var/lib/botyaradm и текущая папка приложения
  - Проверку установленных в системе дисплей-менеджеров (SDDM, GDM, LightDM,
    Ly, LXDM, SLiM, XDM, COSMIC Greeter и др. + ручной ввод с проверкой)
  - Возможность включить выбранный DM обратно ИЛИ не включать никакой DM
    (оставив стандартный вход через TTY / getty@tty1)
"""

from __future__ import annotations

import json
import os
import pwd
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent

# Справочник известных дисплей-менеджеров:
# (id, отображаемое_имя, бинарники, systemd_юниты, openrc/runit_имена)
KNOWN_DISPLAY_MANAGERS: list[tuple[str, str, list[str], list[str], list[str]]] = [
    ("sddm", "SDDM", ["sddm"], ["sddm.service"], ["sddm"]),
    ("gdm", "GDM (GNOME)", ["gdm", "gdm3"], ["gdm.service", "gdm3.service"], ["gdm"]),
    ("lightdm", "LightDM", ["lightdm"], ["lightdm.service"], ["lightdm"]),
    ("ly", "Ly", ["ly"], ["ly.service", "ly@tty2.service", "ly@tty1.service"], ["ly"]),
    ("lxdm", "LXDM", ["lxdm", "lxdm-binary"], ["lxdm.service"], ["lxdm"]),
    ("slim", "SLiM", ["slim"], ["slim.service"], ["slim"]),
    ("xdm", "XDM", ["xdm"], ["xdm.service"], ["xdm"]),
    (
        "cosmic-greeter",
        "COSMIC Greeter",
        ["cosmic-greeter", "cosmic-greeter-daemon"],
        ["cosmic-greeter.service"],
        ["cosmic-greeter"],
    ),
    ("lemurs", "Lemurs", ["lemurs"], ["lemurs.service"], ["lemurs"]),
    ("emptty", "emptty", ["emptty"], ["emptty.service"], ["emptty"]),
]

_SYSTEMD_UNIT_DIRS = (
    Path("/etc/systemd/system"),
    Path("/usr/lib/systemd/system"),
    Path("/lib/systemd/system"),
    Path("/run/systemd/system"),
)

_BIN_SEARCH_DIRS = (
    "/usr/local/sbin",
    "/usr/local/bin",
    "/usr/sbin",
    "/usr/bin",
    "/sbin",
    "/bin",
)


@dataclass
class InstalledDM:
    dm_id: str
    display_name: str
    service_name: str
    binary_path: str | None = None
    was_previous: bool = False


@dataclass
class DetectedInstallation:
    greetd_configured: bool = False
    greetd_backup: Path | None = None
    greetd_service_enabled: bool = False
    polkit_rule: Path | None = None
    #: /etc/pam.d/greetd, если в нём стоит наш хук pam_nopasswd.py
    pam_hook: Path | None = None
    #: /etc/pam.d/greetd.bak.botyaradm — оригинальный PAM-стек
    pam_backup: Path | None = None
    greetd_dropins: list[Path] = field(default_factory=list)
    systemd_service: Path | None = None
    getty_autologin_files: list[Path] = field(default_factory=list)
    shell_configs: list[Path] = field(default_factory=list)
    xinitrc_files: list[Path] = field(default_factory=list)
    cli_wrapper: Path | None = None
    dirs_to_remove: list[Path] = field(default_factory=list)
    previous_dm: str | None = None


# ─── Локализация CLI-диалогов удаления ──────────────────────────────────────


def _detect_uninstall_lang(args: list[str]) -> str:
    for idx, arg in enumerate(args):
        if arg == "--lang" and idx + 1 < len(args):
            val = args[idx + 1].strip().lower()
            if val in ("ru", "en"):
                return val
        if arg.startswith("--lang="):
            val = arg.split("=", 1)[1].strip().lower()
            if val in ("ru", "en"):
                return val

    # Пробуем прочитать сохранённый язык из settings.json (сначала единый /var/lib/botyaradm)
    candidates: list[Path] = [Path("/var/lib/botyaradm/settings.json")]
    sudo_user = os.environ.get("SUDO_USER", "").strip()
    if sudo_user:
        try:
            candidates.append(
                Path(pwd.getpwnam(sudo_user).pw_dir) / ".config" / "botyaradm" / "settings.json"
            )
        except KeyError:
            pass
    candidates.append(Path.home() / ".config" / "botyaradm" / "settings.json")

    for cfg_path in candidates:
        try:
            if cfg_path.is_file():
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                lang = data.get("language")
                if lang in ("ru", "en"):
                    return lang
        except (OSError, ValueError, TypeError):
            continue

    sys_lang = (os.environ.get("LC_ALL") or os.environ.get("LANG") or "").lower()
    if sys_lang.startswith("en"):
        return "en"
    return "ru"


_MSG: dict[str, dict[str, str]] = {
    "ru": {
        "banner": "╔══════════════════════════════════════════════════════════════╗\n"
                  "║              Удаление botyaradm (--uninstall)                ║\n"
                  "╚══════════════════════════════════════════════════════════════╝",
        "detected_hdr": "Обнаруженные компоненты botyaradm:",
        "nothing_found": "Не обнаружено установленных системных сервисов или конфигов botyaradm.",
        "item_greetd": "Интеграция greetd (/etc/greetd/config.toml)",
        "item_greetd_bak": "  └─ будет восстановлен бэкап: {path}",
        "item_greetd_def": "  └─ будет записан стандартный конфиг greetd (agreety)",
        "item_polkit": "Правило Polkit для питания ({path})",
        "item_greetd_dropin": "Drop-in greetd.service ({path})",
        "item_systemd": "Системный сервис systemd ({path})",
        "item_getty": "Автологин getty@tty1 ({files})",
        "item_shell": "Автозапуск в профиле оболочки: {path}",
        "item_xinitrc": "Временный файл X11: {path}",
        "item_wrapper": "CLI-команда: {path}",
        "item_dir": "Папка botyaradm: {path}",
        "ask_remove_getty": "Удалить также настройку автологина getty@tty1? [Y/n]: ",
        "dm_section_hdr": "Настройка дисплей-менеджера после удаления:",
        "dm_installed_hdr": "Проверены дисплей-менеджеры в системе. Доступные варианты:",
        "dm_none_installed": "Другие графические дисплей-менеджеры (sddm, gdm, lightdm и др.) не установлены.",
        "dm_not_installed_note": "Не установлены в системе: {names}",
        "dm_prev_badge": " [был включён ранее]",
        "dm_installed_badge": " [установлен: {svc}]",
        "dm_opt_none": "Не включать никакой DM (оставить чистый вход через TTY)",
        "dm_opt_custom": "Ввести имя другого дисплей-менеджера вручную (с проверкой)",
        "dm_opt_keep_greetd": "Оставить greetd включённым (с восстановленным конфигом без botyaradm)",
        "dm_prompt_choice": "Выбери вариант [0-{max_n}, по умолчанию {default}]: ",
        "dm_custom_prompt": "Введи имя дисплей-менеджера или сервиса (например, sddm) [пусто — отмена]: ",
        "dm_custom_not_found": "  [!] '{name}' не найден: ни бинарник, ни сервис не установлены в системе!",
        "dm_custom_found": "  [+] Найден установленный сервис: {svc}",
        "invalid_choice": "  [!] Некорректный выбор. Введи число из списка.",
        "confirm_uninstall": "\nПродолжить удаление botyaradm с выбранными параметрами? [y/N]: ",
        "cancelled": "Удаление отменено. Никакие файлы не были изменены.",
        "need_sudo": "\n[*] Для изменения системных сервисов и папок потребуются права root (sudo)...",
        "no_sudo_err": "[!] Ошибка: требуются права root, но sudo/doas не найден. Запусти скрипт через root.",
        "step_greetd_restore": "[+] Восстановлен конфиг /etc/greetd/config.toml",
        "step_greetd_disable": "[+] Сервис greetd отключён",
        "step_polkit_rm": "[+] Удалено правило Polkit: {path}",
        "item_pam_hook": "PAM-хук входа без пароля ({path})",
        "step_pam_hook_rm": "[+] Восстановлен исходный PAM-стек greetd: {path}",
        "step_greetd_dropin_rm": "[+] Удалён drop-in greetd.service: {path}",
        "step_systemd_rm": "[+] Отключён и удалён сервис botyaradm.service",
        "step_getty_rm": "[+] Удалён автологин getty@tty1 ({path})",
        "step_shell_clean": "[+] Очищен блок botyaradm из {path} (бэкап: {bak})",
        "step_file_rm": "[+] Удалён файл: {path}",
        "step_dir_rm": "[+] Удалена папка: {path}",
        "step_dm_enabled": "[+] Включён дисплей-менеджер: {svc}",
        "step_dm_failed": "[!] Не удалось включить {svc}: {err}",
        "step_tty_enabled": "[+] Оставлен стандартный вход в TTY (getty@tty1 включён, сторонние DM не включались)",
        "gui_notice": "[i] Примечание: изменения дисплей-менеджера вступят в силу после перезагрузки (текущая сессия не прервана).",
        "done": "\n[✓] botyaradm успешно удалён! Спасибо за использование!",
    },
    "en": {
        "banner": "╔══════════════════════════════════════════════════════════════╗\n"
                  "║             botyaradm Uninstaller (--uninstall)              ║\n"
                  "╚══════════════════════════════════════════════════════════════╝",
        "detected_hdr": "Detected botyaradm components:",
        "nothing_found": "No installed botyaradm system services or configs were detected.",
        "item_greetd": "greetd integration (/etc/greetd/config.toml)",
        "item_greetd_bak": "  └─ backup will be restored: {path}",
        "item_greetd_def": "  └─ default greetd config (agreety) will be written",
        "item_polkit": "Polkit power rule ({path})",
        "item_greetd_dropin": "greetd.service drop-in ({path})",
        "item_systemd": "Systemd service ({path})",
        "item_getty": "getty@tty1 autologin ({files})",
        "item_shell": "Shell profile autostart: {path}",
        "item_xinitrc": "Temporary X11 file: {path}",
        "item_wrapper": "CLI wrapper: {path}",
        "item_dir": "botyaradm directory: {path}",
        "ask_remove_getty": "Also remove the getty@tty1 autologin override? [Y/n]: ",
        "dm_section_hdr": "Display Manager configuration after uninstall:",
        "dm_installed_hdr": "Checked installed Display Managers on this system. Options:",
        "dm_none_installed": "No other graphical display managers (sddm, gdm, lightdm, etc.) are installed.",
        "dm_not_installed_note": "Not installed on this system: {names}",
        "dm_prev_badge": " [previously enabled]",
        "dm_installed_badge": " [installed: {svc}]",
        "dm_opt_none": "Do not enable any DM (keep plain TTY login)",
        "dm_opt_custom": "Enter another display manager name manually (with install check)",
        "dm_opt_keep_greetd": "Keep greetd enabled (with restored config without botyaradm)",
        "dm_prompt_choice": "Select an option [0-{max_n}, default {default}]: ",
        "dm_custom_prompt": "Enter display manager or service name (e.g. sddm) [empty to cancel]: ",
        "dm_custom_not_found": "  [!] '{name}' was not found: neither binary nor service is installed!",
        "dm_custom_found": "  [+] Found installed service: {svc}",
        "invalid_choice": "  [!] Invalid choice. Please enter a number from the list.",
        "confirm_uninstall": "\nProceed with uninstalling botyaradm? [y/N]: ",
        "cancelled": "Uninstall cancelled. No files were modified.",
        "need_sudo": "\n[*] Root privileges (sudo) are required to update system services/folders...",
        "no_sudo_err": "[!] Error: root privileges required, but sudo/doas was not found. Run as root.",
        "step_greetd_restore": "[+] Restored /etc/greetd/config.toml",
        "step_greetd_disable": "[+] Disabled greetd service",
        "step_polkit_rm": "[+] Removed Polkit rule: {path}",
        "item_pam_hook": "Passwordless-login PAM hook ({path})",
        "step_pam_hook_rm": "[+] Restored original greetd PAM stack: {path}",
        "step_greetd_dropin_rm": "[+] Removed greetd.service drop-in: {path}",
        "step_systemd_rm": "[+] Disabled and removed botyaradm.service",
        "step_getty_rm": "[+] Removed getty@tty1 autologin ({path})",
        "step_shell_clean": "[+] Cleaned botyaradm block from {path} (backup: {bak})",
        "step_file_rm": "[+] Removed file: {path}",
        "step_dir_rm": "[+] Removed directory: {path}",
        "step_dm_enabled": "[+] Enabled display manager: {svc}",
        "step_dm_failed": "[!] Failed to enable {svc}: {err}",
        "step_tty_enabled": "[+] Standard TTY login kept (getty@tty1 enabled, no DM enabled)",
        "gui_notice": "[i] Note: display manager changes will take effect on next reboot (your current session was not interrupted).",
        "done": "\n[✓] botyaradm has been uninstalled! Thanks for using it!",
    },
}


def _m(lang: str, key: str, **kwargs: object) -> str:
    text = _MSG.get(lang, _MSG["ru"]).get(key, key)
    return text.format(**kwargs) if kwargs else text


# ─── Вспомогательные функции проверки системы и сервисов ────────────────────


def _detect_init_system() -> str:
    if Path("/run/systemd/system").exists() or shutil.which("systemctl") is not None:
        return "systemd"
    if shutil.which("rc-update") is not None:
        return "openrc"
    if Path("/var/service").is_dir() or Path("/run/runit/service").is_dir():
        return "runit"
    return "unknown"


def _which_any(binary: str) -> str | None:
    found = shutil.which(binary)
    if found:
        return found
    for d in _BIN_SEARCH_DIRS:
        candidate = Path(d) / binary
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def _find_service_unit(
    systemd_units: list[str],
    init_names: list[str],
) -> str | None:
    init_sys = _detect_init_system()
    if init_sys == "systemd":
        for unit in systemd_units:
            for udir in _SYSTEMD_UNIT_DIRS:
                if (udir / unit).exists():
                    return unit
            # Проверка шаблонных юнитов вида ly@.service
            if "@" in unit:
                prefix = unit.split("@", 1)[0] + "@.service"
                for udir in _SYSTEMD_UNIT_DIRS:
                    if (udir / prefix).exists():
                        return unit
    elif init_sys == "openrc":
        for name in init_names:
            if (Path("/etc/init.d") / name).exists():
                return name
    elif init_sys == "runit":
        for name in init_names:
            if (Path("/etc/sv") / name).is_dir() or (Path("/etc/runit/sv") / name).is_dir():
                return name
    return None


def detect_installed_dms(previous_dm: str | None = None) -> tuple[list[InstalledDM], list[str]]:
    """
    Проверяет установленные в системе дисплей-менеджеры.
    Возвращает (список_установленных, список_названий_не_установленных).
    """
    installed: list[InstalledDM] = []
    missing_names: list[str] = []
    prev_norm = (previous_dm or "").strip().lower().removesuffix(".service")

    for dm_id, title, binaries, units, init_names in KNOWN_DISPLAY_MANAGERS:
        bin_path = None
        for b in binaries:
            bin_path = _which_any(b)
            if bin_path:
                break
        svc = _find_service_unit(units, init_names)

        if bin_path or svc:
            effective_svc = svc or (units[0] if _detect_init_system() == "systemd" else init_names[0])
            was_prev = bool(
                prev_norm
                and (
                    prev_norm == dm_id
                    or prev_norm == effective_svc.lower().removesuffix(".service")
                    or any(prev_norm == u.lower().removesuffix(".service") for u in units)
                )
            )
            installed.append(
                InstalledDM(
                    dm_id=dm_id,
                    display_name=title,
                    service_name=effective_svc,
                    binary_path=bin_path,
                    was_previous=was_prev,
                )
            )
        else:
            missing_names.append(dm_id)

    # Ранее использовавшийся DM поднимаем наверх списка
    installed.sort(key=lambda item: (not item.was_previous, item.display_name.lower()))
    return installed, missing_names


def verify_custom_dm(raw_name: str) -> InstalledDM | None:
    """
    Проверяет, установлен ли введённый пользователем дисплей-менеджер.
    Возвращает InstalledDM или None, если ни бинарник, ни сервис не найдены.
    """
    cleaned = raw_name.strip()
    if not cleaned:
        return None

    base = cleaned.removesuffix(".service")
    unit = cleaned if cleaned.endswith(".service") else f"{cleaned}.service"

    bin_path = _which_any(base)
    svc = _find_service_unit([unit], [base])
    if not bin_path and _detect_init_system() == "systemd" and shutil.which("systemctl"):
        try:
            proc = subprocess.run(
                ["systemctl", "cat", unit],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                svc = unit
        except (OSError, subprocess.TimeoutExpired):
            pass

    if not bin_path and not svc:
        return None

    effective_svc = svc or (unit if _detect_init_system() == "systemd" else base)
    return InstalledDM(
        dm_id=base,
        display_name=base,
        service_name=effective_svc,
        binary_path=bin_path,
    )


# ─── Очистка блоков автозапуска из конфигов fish / bash / zsh ──────────────


def clean_shell_config_text(content: str, is_fish: bool) -> tuple[str, bool]:
    """
    Аккуратно вырезает блок автозапуска botyaradm (и алиасы botyaradm) из текста
    конфига оболочки, не затрагивая остальные пользовательские настройки.

    Возвращает (новый_текст, были_ли_изменения).
    """
    if "botyaradm" not in content and "BOTYARADM" not in content:
        return content, False

    original = content

    # 1. Явные маркеры # >>> botyaradm >>> ... # <<< botyaradm <<<
    marker_re = re.compile(
        r"^[ \t]*#[ \t]*>>>[ \t]*botyaradm[^\n]*\n.*?^[ \t]*#[ \t]*<<<[ \t]*botyaradm[^\n]*\n?",
        re.MULTILINE | re.DOTALL,
    )
    content = marker_re.sub("", content)

    lines = content.splitlines(keepends=True)

    if is_fish:
        content = "".join(_strip_fish_botyaradm_blocks(lines))
    else:
        content = "".join(_strip_posix_botyaradm_blocks(lines))

    # Удаляем одиночные строки alias с botyaradm/main.py
    kept_lines: list[str] = []
    for line in content.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("alias ") and "botyaradm" in stripped:
            continue
        kept_lines.append(line)
    content = "".join(kept_lines)

    # Схлопываем 3+ подряд пустых строк до максимум 2
    content = re.sub(r"\n{3,}", "\n\n", content)
    return content, (content != original)


def _strip_fish_botyaradm_blocks(lines: list[str]) -> list[str]:
    """Удаляет вложенный блок `if test ... botyaradm ... end` (и опустевший `if status is-login`)."""
    open_kw = re.compile(r"^(if|for|while|switch|function|begin)\b")
    close_kw = re.compile(r"^end\b")

    def _find_matching_end(start_idx: int) -> int | None:
        depth = 0
        for idx in range(start_idx, len(lines)):
            code = lines[idx].split("#", 1)[0].strip()
            if not code:
                continue
            # Учитываем возможные `; end` в одной строке
            for part in [p.strip() for p in code.split(";") if p.strip()]:
                if open_kw.match(part):
                    depth += 1
                elif close_kw.match(part):
                    depth -= 1
                    if depth == 0:
                        return idx
        return None

    # Сначала удаляем самый внутренний `if ... end`, содержащий botyaradm
    changed = True
    current = list(lines)
    while changed:
        changed = False
        lines = current
        for i, line in enumerate(lines):
            code = line.split("#", 1)[0].strip()
            if not code.startswith("if "):
                continue
            end_i = _find_matching_end(i)
            if end_i is None:
                continue
            block_text = "".join(lines[i : end_i + 1])
            if "botyaradm" not in block_text and "BOTYARADM" not in block_text:
                continue
            # Проверяем, есть ли внутри дочерний `if ... end`, который сам содержит botyaradm
            has_inner = False
            for j in range(i + 1, end_i):
                sub_code = lines[j].split("#", 1)[0].strip()
                if sub_code.startswith("if "):
                    sub_end = _find_matching_end(j)
                    if sub_end is not None and sub_end <= end_i:
                        sub_text = "".join(lines[j : sub_end + 1])
                        if "botyaradm" in sub_text or "BOTYARADM" in sub_text:
                            has_inner = True
                            break
            if has_inner:
                continue
            current = lines[:i] + lines[end_i + 1 :]
            changed = True
            break

    # Если после удаления остался пустой `if status is-login ... end`, убираем его тоже
    lines = current
    for i, line in enumerate(lines):
        code = line.split("#", 1)[0].strip()
        if re.match(r"^if\s+status\s+is-login\b", code):
            end_i = _find_matching_end(i)
            if end_i is not None:
                inner = [
                    ln for ln in lines[i + 1 : end_i]
                    if ln.split("#", 1)[0].strip()
                ]
                if not inner:
                    return lines[:i] + lines[end_i + 1 :]
    return lines


def _strip_posix_botyaradm_blocks(lines: list[str]) -> list[str]:
    """Удаляет блок `if ... then ... botyaradm ... fi` из конфигов bash/zsh/sh."""
    if_kw = re.compile(r"^if\b")
    fi_kw = re.compile(r"^fi\b")

    def _find_matching_fi(start_idx: int) -> int | None:
        depth = 0
        for idx in range(start_idx, len(lines)):
            code = lines[idx].split("#", 1)[0].strip()
            if not code:
                continue
            for part in [p.strip() for p in code.split(";") if p.strip()]:
                if if_kw.match(part):
                    depth += 1
                elif fi_kw.match(part):
                    depth -= 1
                    if depth == 0:
                        return idx
        return None

    changed = True
    current = list(lines)
    while changed:
        changed = False
        lines = current
        for i, line in enumerate(lines):
            code = line.split("#", 1)[0].strip()
            if not if_kw.match(code):
                continue
            end_i = _find_matching_fi(i)
            if end_i is None:
                continue
            block_text = "".join(lines[i : end_i + 1])
            if "botyaradm" not in block_text and "BOTYARADM" not in block_text:
                continue
            has_inner = False
            for j in range(i + 1, end_i):
                sub_code = lines[j].split("#", 1)[0].strip()
                if if_kw.match(sub_code):
                    sub_end = _find_matching_fi(j)
                    if sub_end is not None and sub_end <= end_i:
                        sub_text = "".join(lines[j : sub_end + 1])
                        if "botyaradm" in sub_text or "BOTYARADM" in sub_text:
                            has_inner = True
                            break
            if has_inner:
                continue
            current = lines[:i] + lines[end_i + 1 :]
            changed = True
            break
    return current


# ─── Обнаружение установленных компонентов botyaradm ───────────────────────


def _collect_candidate_homes() -> list[Path]:
    homes: list[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp not in seen and p.is_dir():
            seen.add(rp)
            homes.append(p)

    sudo_user = os.environ.get("SUDO_USER", "").strip()
    if sudo_user:
        try:
            _add(Path(pwd.getpwnam(sudo_user).pw_dir))
        except KeyError:
            pass
    _add(Path.home())

    home_root = Path("/home")
    if home_root.is_dir():
        try:
            for child in sorted(home_root.iterdir()):
                if child.is_dir():
                    _add(child)
        except OSError:
            pass
    return homes


def _is_safe_botyaradm_dir(path: Path) -> bool:
    """Гарантирует, что удаляемая папка — именно директория botyaradm, а не системный корень."""
    try:
        resolved = path.resolve()
    except OSError:
        return False

    forbidden = {
        Path("/"),
        Path("/home"),
        Path("/root"),
        Path("/opt"),
        Path("/usr"),
        Path("/usr/local"),
        Path("/var"),
        Path("/var/lib"),
        Path("/etc"),
        Path("/tmp"),
    }
    if resolved in forbidden or len(resolved.parts) < 3:
        return False

    if resolved.name == "botyaradm":
        return True
    return (resolved / "main.py").is_file() and (resolved / "themes.py").is_file()


def _is_greetd_service_enabled() -> bool:
    init_sys = _detect_init_system()
    if init_sys == "systemd" and shutil.which("systemctl"):
        try:
            proc = subprocess.run(
                ["systemctl", "is-enabled", "greetd.service"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return proc.returncode == 0 and "enabled" in (proc.stdout or "")
        except (OSError, subprocess.TimeoutExpired):
            return False
    if init_sys == "openrc":
        return any(Path("/etc/runlevels").glob("*/greetd"))
    if init_sys == "runit":
        return Path("/var/service/greetd").exists() or Path("/run/runit/service/greetd").exists()
    return False


def detect_installation() -> DetectedInstallation:
    """Сканирует систему на наличие всех артефактов установки botyaradm."""
    info = DetectedInstallation()

    # 1. greetd
    greetd_cfg = Path("/etc/greetd/config.toml")
    try:
        if greetd_cfg.is_file():
            txt = greetd_cfg.read_text(encoding="utf-8", errors="replace")
            if "botyaradm" in txt:
                info.greetd_configured = True
    except OSError:
        pass

    for bak_name in ("/etc/greetd/config.toml.bak.botyaradm", "/etc/greetd/config.toml.bak"):
        bak = Path(bak_name)
        if bak.is_file():
            info.greetd_backup = bak
            break

    info.greetd_service_enabled = _is_greetd_service_enabled()

    # PAM-хук «вход без пароля» (его добавляет greetd-install.sh):
    #  /etc/pam.d/greetd + строка pam_nopasswd.py + бэкап оригинального стека.
    pam_service = Path("/etc/pam.d/greetd")
    pam_backup = Path("/etc/pam.d/greetd.bak.botyaradm")
    try:
        if pam_service.is_file() and "pam_nopasswd.py" in pam_service.read_text(
            encoding="utf-8", errors="replace"
        ):
            info.pam_hook = pam_service
            if pam_backup.is_file():
                info.pam_backup = pam_backup
    except OSError:
        pass

    polkit_rule = Path("/etc/polkit-1/rules.d/50-botyaradm-greetd.rules")
    try:
        if polkit_rule.exists():
            info.polkit_rule = polkit_rule
    except PermissionError:
        # В /etc/polkit-1/rules.d обычно права 750 root:polkitd — проверим наличие родителя
        pass

    # Drop-in'ы, которые ставит greetd-install.sh (restart.conf / vt.conf):
    # удаляем только те, что действительно относятся к botyaradm.
    dropin_dir = Path("/etc/systemd/system/greetd.service.d")
    for name in ("restart.conf", "vt.conf"):
        candidate = dropin_dir / name
        try:
            if candidate.is_file():
                info.greetd_dropins.append(candidate)
        except OSError:
            continue

    prev_dm_file = Path("/var/lib/botyaradm/previous_dm")
    try:
        if prev_dm_file.is_file():
            val = prev_dm_file.read_text(encoding="utf-8").strip()
            if val:
                info.previous_dm = val
    except OSError:
        pass

    # 2. systemd botyaradm.service
    sysd_unit = Path("/etc/systemd/system/botyaradm.service")
    if sysd_unit.exists():
        info.systemd_service = sysd_unit

    # 3. getty@tty1 autologin drop-in
    getty_dropin_dir = Path("/etc/systemd/system/getty@tty1.service.d")
    if getty_dropin_dir.is_dir():
        try:
            for conf in sorted(getty_dropin_dir.glob("*.conf")):
                txt = conf.read_text(encoding="utf-8", errors="replace")
                if "--autologin" in txt or "botyaradm" in txt:
                    info.getty_autologin_files.append(conf)
        except OSError:
            pass

    # 4. Конфиги оболочек и ~/.xinitrc.botyaradm
    shell_rel_paths = (
        ".config/fish/config.fish",
        ".bash_profile",
        ".bashrc",
        ".profile",
        ".zprofile",
        ".zshrc",
    )
    homes = _collect_candidate_homes()
    for home in homes:
        for rel in shell_rel_paths:
            candidate = home / rel
            try:
                if candidate.is_file():
                    txt = candidate.read_text(encoding="utf-8", errors="replace")
                    if "botyaradm" in txt or "BOTYARADM" in txt:
                        info.shell_configs.append(candidate)
            except OSError:
                continue

        xinitrc = home / ".xinitrc.botyaradm"
        try:
            if xinitrc.exists():
                info.xinitrc_files.append(xinitrc)
        except OSError:
            pass

    # 5. CLI-обёртка /usr/local/bin/botyaradm
    wrapper = Path("/usr/local/bin/botyaradm")
    try:
        if wrapper.is_symlink() or wrapper.is_file():
            if wrapper.is_symlink():
                info.cli_wrapper = wrapper
            else:
                txt = wrapper.read_text(encoding="utf-8", errors="replace")
                if "botyaradm" in txt:
                    info.cli_wrapper = wrapper
    except OSError:
        pass

    # 6. Директории botyaradm
    dir_candidates: list[Path] = [
        APP_DIR,
        Path("/opt/botyaradm"),
        Path("/var/lib/botyaradm"),
    ]
    for home in homes:
        dir_candidates.append(home / ".config" / "botyaradm")

    seen_dirs: set[Path] = set()
    for d in dir_candidates:
        try:
            if not d.exists():
                continue
            resolved = d.resolve()
        except OSError:
            continue
        if resolved in seen_dirs:
            continue
        if _is_safe_botyaradm_dir(d):
            seen_dirs.add(resolved)
            info.dirs_to_remove.append(d)

    return info


# ─── Привилегированное выполнение команд при необходимости ─────────────────


class _PrivilegeHelper:
    def __init__(self, lang: str) -> None:
        self.lang = lang
        self._announced = False

    def _tool(self) -> str | None:
        if os.geteuid() == 0:
            return ""
        for cmd in ("sudo", "doas"):
            if shutil.which(cmd):
                return cmd
        return None

    def run_root(self, args: list[str], check: bool = False) -> subprocess.CompletedProcess[str]:
        if os.geteuid() == 0:
            return subprocess.run(args, capture_output=True, text=True, check=check)

        tool = self._tool()
        if tool is None:
            print(_m(self.lang, "no_sudo_err"), file=sys.stderr)
            sys.exit(1)

        if not self._announced:
            print(_m(self.lang, "need_sudo"))
            self._announced = True
            # Сначала прогреваем sudo с интерактивным терминалом для ввода пароля
            subprocess.run([tool, "true"])

        return subprocess.run([tool] + args, capture_output=True, text=True, check=check)

    def write_root_file(self, target: Path, content: str, mode: int = 0o644) -> bool:
        if os.geteuid() == 0 or (target.parent.exists() and os.access(target.parent, os.W_OK)):
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                target.chmod(mode)
                return True
            except OSError:
                if os.geteuid() == 0:
                    return False

        tool = self._tool()
        if tool is None:
            return False
        if not self._announced:
            print(_m(self.lang, "need_sudo"))
            self._announced = True
            subprocess.run([tool, "true"])

        proc = subprocess.run(
            [tool, "tee", str(target)],
            input=content,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if proc.returncode == 0:
            subprocess.run([tool, "chmod", oct(mode)[2:], str(target)], capture_output=True)
            return True
        return False

    def remove_path(self, target: Path) -> bool:
        try:
            if target.is_symlink() or target.is_file():
                target.unlink()
                return True
            if target.is_dir():
                shutil.rmtree(target)
                return True
            return False
        except PermissionError:
            res = self.run_root(["rm", "-rf", str(target)])
            return res.returncode == 0
        except OSError:
            return False


def _detect_greetd_user() -> str:
    for name in ("greeter", "_greetd", "greetd"):
        try:
            pwd.getpwnam(name)
            return name
        except KeyError:
            continue
    return "greeter"


def _default_greetd_toml() -> str:
    user = _detect_greetd_user()
    agreety_bin = _which_any("agreety") or "agreety"
    return (
        "[terminal]\n"
        "vt = 1\n\n"
        "[default_session]\n"
        f'command = "{agreety_bin} --cmd /bin/sh"\n'
        f'user = "{user}"\n'
    )


def _enable_service(priv: _PrivilegeHelper, service_name: str) -> tuple[bool, str]:
    init_sys = _detect_init_system()
    if init_sys == "systemd":
        # Используем --force чтобы безопасно переключить симлинк display-manager.service,
        # но БЕЗ --now, чтобы не убить текущую графическую сессию пользователя во время удаления!
        res = priv.run_root(["systemctl", "enable", "--force", service_name])
        if res.returncode == 0:
            return True, ""
        err = (res.stderr or res.stdout or "").strip()
        return False, err or f"exit {res.returncode}"
    if init_sys == "openrc":
        svc = service_name.removesuffix(".service")
        res = priv.run_root(["rc-update", "add", svc, "default"])
        return (res.returncode == 0, (res.stderr or "").strip())
    if init_sys == "runit":
        svc = service_name.removesuffix(".service")
        sv_src = Path("/etc/sv") / svc
        if not sv_src.is_dir():
            sv_src = Path("/etc/runit/sv") / svc
        dest_dir = Path("/var/service") if Path("/var/service").is_dir() else Path("/run/runit/service")
        res = priv.run_root(["ln", "-sfn", str(sv_src), str(dest_dir / svc)])
        return (res.returncode == 0, (res.stderr or "").strip())
    return False, "Unsupported init system"


def _disable_service(priv: _PrivilegeHelper, service_name: str) -> None:
    init_sys = _detect_init_system()
    if init_sys == "systemd":
        priv.run_root(["systemctl", "disable", service_name])
    elif init_sys == "openrc":
        priv.run_root(["rc-update", "del", service_name.removesuffix(".service"), "default"])
    elif init_sys == "runit":
        svc = service_name.removesuffix(".service")
        for d in (Path("/var/service"), Path("/run/runit/service")):
            if (d / svc).is_symlink():
                priv.remove_path(d / svc)


# ─── Интерактивный сценарий --uninstall ────────────────────────────────────


def _prompt_input(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        return ""


def run_uninstaller(argv: list[str] | None = None) -> int:
    """
    Запускает интерактивное удаление botyaradm.
    Возвращает код завершения (0 — успех или отмена пользователем).
    """
    args = argv if argv is not None else sys.argv[1:]
    assume_yes = "-y" in args or "--yes" in args
    lang = _detect_uninstall_lang(args)

    print()
    print(_m(lang, "banner"))
    print()

    info = detect_installation()
    installed_dms, missing_dms = detect_installed_dms(info.previous_dm)

    # 1. Выводим сводку обнаруженных компонентов
    print(_m(lang, "detected_hdr"))
    any_found = False

    if info.greetd_configured:
        any_found = True
        print(f"  • {_m(lang, 'item_greetd')}")
        if info.greetd_backup:
            print(f"  {_m(lang, 'item_greetd_bak', path=info.greetd_backup)}")
        else:
            print(f"  {_m(lang, 'item_greetd_def')}")

    if info.polkit_rule:
        any_found = True
        print(f"  • {_m(lang, 'item_polkit', path=info.polkit_rule)}")

    for dropin in info.greetd_dropins:
        any_found = True
        print(f"  • {_m(lang, 'item_greetd_dropin', path=dropin)}")

    if info.systemd_service:
        any_found = True
        print(f"  • {_m(lang, 'item_systemd', path=info.systemd_service)}")

    if info.getty_autologin_files:
        any_found = True
        files_str = ", ".join(str(p) for p in info.getty_autologin_files)
        print(f"  • {_m(lang, 'item_getty', files=files_str)}")

    for sh_cfg in info.shell_configs:
        any_found = True
        print(f"  • {_m(lang, 'item_shell', path=sh_cfg)}")

    for xin in info.xinitrc_files:
        any_found = True
        print(f"  • {_m(lang, 'item_xinitrc', path=xin)}")

    if info.cli_wrapper:
        any_found = True
        print(f"  • {_m(lang, 'item_wrapper', path=info.cli_wrapper)}")

    for d in info.dirs_to_remove:
        any_found = True
        print(f"  • {_m(lang, 'item_dir', path=d)}")

    if not any_found:
        print(f"  {_m(lang, 'nothing_found')}")

    print()

    # 2. Спрашиваем про удаление автологина getty@tty1 (если он обнаружен)
    remove_getty_autologin = False
    if info.getty_autologin_files:
        if assume_yes:
            remove_getty_autologin = True
        else:
            ans = _prompt_input(_m(lang, "ask_remove_getty")).strip().lower()
            remove_getty_autologin = ans in ("", "y", "yes", "д", "да")
        print()

    # 3. Выбор дисплей-менеджера (с проверкой установленных в системе)
    print(_m(lang, "dm_section_hdr"))
    print(f"  {_m(lang, 'dm_installed_hdr')}")
    if not installed_dms:
        print(f"  {_m(lang, 'dm_none_installed')}")
    elif missing_dms:
        print(f"  ({_m(lang, 'dm_not_installed_note', names=', '.join(missing_dms))})")
    print()

    # Формируем меню вариантов:
    #   0 -> Не включать никакой DM (чистый TTY)
    #   1..K -> Установленные DM
    #   (опционально) Оставить greetd с восстановленным конфигом (если есть бэкап)
    #   last -> Ввести другой DM вручную
    menu_entries: list[tuple[str, InstalledDM | None]] = [
        ("none", None),
    ]
    print(f"    0) {_m(lang, 'dm_opt_none')}")

    default_choice = 0
    for dm in installed_dms:
        idx = len(menu_entries)
        menu_entries.append(("dm", dm))
        prev_tag = _m(lang, "dm_prev_badge") if dm.was_previous else ""
        inst_tag = _m(lang, "dm_installed_badge", svc=dm.service_name)
        print(f"    {idx}) {dm.display_name}{inst_tag}{prev_tag}")
        if dm.was_previous and default_choice == 0:
            default_choice = idx

    if info.greetd_configured and info.greetd_backup:
        idx = len(menu_entries)
        menu_entries.append(("keep_greetd", None))
        print(f"    {idx}) {_m(lang, 'dm_opt_keep_greetd')}")

    custom_idx = len(menu_entries)
    menu_entries.append(("custom", None))
    print(f"    {custom_idx}) {_m(lang, 'dm_opt_custom')}")
    print()

    chosen_mode = "none"
    chosen_dm: InstalledDM | None = None

    if assume_yes:
        chosen_mode, chosen_dm = menu_entries[default_choice]
    else:
        while True:
            raw_sel = _prompt_input(
                _m(
                    lang,
                    "dm_prompt_choice",
                    max_n=len(menu_entries) - 1,
                    default=default_choice,
                )
            ).strip()
            if not raw_sel:
                sel_num = default_choice
            elif raw_sel.isdigit() and 0 <= int(raw_sel) < len(menu_entries):
                sel_num = int(raw_sel)
            else:
                print(_m(lang, "invalid_choice"))
                continue

            entry_mode, entry_dm = menu_entries[sel_num]
            if entry_mode == "custom":
                custom_raw = _prompt_input(_m(lang, "dm_custom_prompt")).strip()
                if not custom_raw:
                    continue
                verified = verify_custom_dm(custom_raw)
                if verified is None:
                    print(_m(lang, "dm_custom_not_found", name=custom_raw))
                    continue
                print(_m(lang, "dm_custom_found", svc=verified.service_name))
                chosen_mode = "dm"
                chosen_dm = verified
                break

            chosen_mode = entry_mode
            chosen_dm = entry_dm
            break

    # 4. Финальное подтверждение
    if not assume_yes:
        confirm = _prompt_input(_m(lang, "confirm_uninstall")).strip().lower()
        if confirm not in ("y", "yes", "д", "да"):
            print(_m(lang, "cancelled"))
            return 0

    print()
    priv = _PrivilegeHelper(lang)

    # 5. Выполняем удаление по шагам
    # 5.1 greetd
    if info.greetd_configured:
        greetd_cfg = Path("/etc/greetd/config.toml")
        if info.greetd_backup and info.greetd_backup.is_file():
            try:
                bak_content = info.greetd_backup.read_text(encoding="utf-8", errors="replace")
            except OSError:
                bak_content = _default_greetd_toml()
            if priv.write_root_file(greetd_cfg, bak_content, 0o644):
                priv.remove_path(info.greetd_backup)
                print(_m(lang, "step_greetd_restore"))
        else:
            if priv.write_root_file(greetd_cfg, _default_greetd_toml(), 0o644):
                print(_m(lang, "step_greetd_restore"))

        if chosen_mode != "keep_greetd":
            _disable_service(priv, "greetd.service")
            print(_m(lang, "step_greetd_disable"))

    # Проверяем и удаляем правило Polkit (даже если не было видно без root при сканировании)
    polkit_path = Path("/etc/polkit-1/rules.d/50-botyaradm-greetd.rules")
    if info.polkit_rule or os.geteuid() == 0:
        if polkit_path.exists() and priv.remove_path(polkit_path):
            print(_m(lang, "step_polkit_rm", path=polkit_path))
    elif info.greetd_configured:
        res_pk = priv.run_root(["test", "-f", str(polkit_path)])
        if res_pk.returncode == 0 and priv.remove_path(polkit_path):
            print(_m(lang, "step_polkit_rm", path=polkit_path))

    # 5.2 PAM-хук «вход без пароля»: возвращаем оригинальный /etc/pam.d/greetd.
    # Если бэкапа нет, аккуратно вырезаем только наши строки — файл PAM нельзя
    # удалять целиком, иначе greetd перестанет запускаться («PAM service missing»).
    pam_service = Path("/etc/pam.d/greetd")
    pam_backup = Path("/etc/pam.d/greetd.bak.botyaradm")
    hooked = False
    if info.pam_hook or os.geteuid() == 0:
        try:
            hooked = pam_service.is_file() and "pam_nopasswd.py" in pam_service.read_text(
                encoding="utf-8", errors="replace"
            )
        except OSError:
            hooked = False
    if hooked:
        restored = False
        if pam_backup.is_file():
            try:
                original = pam_backup.read_text(encoding="utf-8", errors="replace")
            except OSError:
                original = ""
            if original and priv.write_root_file(pam_service, original, 0o644):
                priv.remove_path(pam_backup)
                restored = True
        if not restored:
            # Бэкапа нет (или он пуст) — вырезаем только свои строки: удалять
            # файл PAM нельзя, иначе greetd не запустится («PAM service missing»).
            try:
                current = pam_service.read_text(encoding="utf-8", errors="replace")
            except OSError:
                current = ""
            keep = [
                line
                for line in current.splitlines(keepends=True)
                if "pam_nopasswd.py" not in line
                and "botyaradm: вход без пароля" not in line
                and "Управляется greetd-install.sh" not in line
            ]
            if "".join(keep) != current:
                priv.write_root_file(pam_service, "".join(keep), 0o644)
        print(_m(lang, "step_pam_hook_rm", path=pam_service))

    # Наши drop-in'ы для greetd.service (restart.conf / vt.conf)
    if info.greetd_dropins or info.greetd_configured:
        dropin_dir = Path("/etc/systemd/system/greetd.service.d")
        candidates = list(info.greetd_dropins)
        if not candidates:
            candidates = [dropin_dir / n for n in ("restart.conf", "vt.conf")]
        removed_dropin = False
        for dropin in candidates:
            if priv.remove_path(dropin):
                print(_m(lang, "step_greetd_dropin_rm", path=dropin))
                removed_dropin = True
        if removed_dropin:
            try:
                if dropin_dir.is_dir() and not any(dropin_dir.iterdir()):
                    priv.remove_path(dropin_dir)
            except OSError:
                pass
            if _detect_init_system() == "systemd":
                priv.run_root(["systemctl", "daemon-reload"])

    # 5.2 systemd botyaradm.service
    if info.systemd_service:
        _disable_service(priv, "botyaradm.service")
        if priv.remove_path(info.systemd_service):
            if _detect_init_system() == "systemd":
                priv.run_root(["systemctl", "daemon-reload"])
            print(_m(lang, "step_systemd_rm"))

    # 5.3 getty@tty1 autologin
    if remove_getty_autologin and info.getty_autologin_files:
        for conf in info.getty_autologin_files:
            if priv.remove_path(conf):
                print(_m(lang, "step_getty_rm", path=conf))
        dropin_dir = Path("/etc/systemd/system/getty@tty1.service.d")
        try:
            if dropin_dir.is_dir() and not any(dropin_dir.iterdir()):
                priv.remove_path(dropin_dir)
        except OSError:
            pass
        if _detect_init_system() == "systemd":
            priv.run_root(["systemctl", "daemon-reload"])

    # 5.4 Конфиги оболочек (с созданием бэкапа .bak.botyaradm и сохранением владельца)
    for sh_cfg in info.shell_configs:
        try:
            st = sh_cfg.stat()
            raw_txt = sh_cfg.read_text(encoding="utf-8", errors="replace")
            is_fish = sh_cfg.name.endswith(".fish")
            cleaned, changed = clean_shell_config_text(raw_txt, is_fish=is_fish)
            if changed:
                bak_path = sh_cfg.with_name(sh_cfg.name + ".bak.botyaradm")
                bak_path.write_text(raw_txt, encoding="utf-8")
                sh_cfg.write_text(cleaned, encoding="utf-8")
                if os.geteuid() == 0:
                    os.chown(bak_path, st.st_uid, st.st_gid)
                    os.chown(sh_cfg, st.st_uid, st.st_gid)
                print(_m(lang, "step_shell_clean", path=sh_cfg, bak=bak_path))
        except OSError:
            continue

    # 5.5 Временные файлы ~/.xinitrc.botyaradm и /tmp/botyaradm-boot-*
    for xin in info.xinitrc_files:
        if priv.remove_path(xin):
            print(_m(lang, "step_file_rm", path=xin))

    for tmp_marker in Path("/tmp").glob("botyaradm-boot-*"):
        priv.remove_path(tmp_marker)

    # 5.6 CLI-обёртка /usr/local/bin/botyaradm
    if info.cli_wrapper and priv.remove_path(info.cli_wrapper):
        print(_m(lang, "step_file_rm", path=info.cli_wrapper))

    # 5.7 Настройка выбранного дисплей-менеджера (или возврат чистого TTY)
    if chosen_mode == "dm" and chosen_dm is not None:
        ok, err = _enable_service(priv, chosen_dm.service_name)
        if ok:
            print(_m(lang, "step_dm_enabled", svc=chosen_dm.service_name))
        else:
            print(_m(lang, "step_dm_failed", svc=chosen_dm.service_name, err=err), file=sys.stderr)
    elif chosen_mode == "none":
        # Если ранее отключали getty@tty1 (например, для botyaradm.service), убеждаемся что он включён
        if (info.systemd_service or info.greetd_configured) and _detect_init_system() == "systemd":
            priv.run_root(["systemctl", "enable", "getty@tty1.service"])
            print(_m(lang, "step_tty_enabled"))

    # 5.8 Удаление папок botyaradm (APP_DIR удаляем самой последней!)
    ordered_dirs = sorted(
        info.dirs_to_remove,
        key=lambda p: (p.resolve() == APP_DIR.resolve(), str(p)),
    )
    # Если текущая рабочая директория находится внутри одной из удаляемых папок,
    # переходим в /tmp, чтобы оболочка не потеряла cwd
    try:
        os.chdir("/tmp")
    except OSError:
        pass

    for target_dir in ordered_dirs:
        if priv.remove_path(target_dir):
            print(_m(lang, "step_dir_rm", path=target_dir))

    if (info.greetd_configured or info.systemd_service or chosen_mode == "dm") and (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        print(_m(lang, "gui_notice"))

    print(_m(lang, "done"))
    return 0
