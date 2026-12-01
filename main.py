"""
main.py — Точка входа botyaradm.

Порядок работы:
  1. Обработка служебных CLI-флагов (--help, --uninstall — работают и в GUI, и в TTY)
  2. Проверка графической сессии (DISPLAY / WAYLAND_DISPLAY)
  3. Очистка терминала до запуска интерфейса
  4. Первый запуск (или --setup): мастер настройки пользователя, пароля и темы
  5. (Опционально) выбор пользователя и проверка системного пароля (PAM / su / greetd IPC)
  6. Обнаружение DE/WM и сортировка по истории
  7. Интерактивное curses-меню (без автовыбора при возврате после «Выход» из DE)
     и запуск выбранной сессии (через greetd или напрямую startx/Wayland)
  8. Очистка терминала после завершения
"""

import os
import sys
import traceback

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # только для аннотаций — во время работы модуль не нужен
    from greetd_ipc import GreetdAuthSession

# `tr` нужен почти каждой функции этого файла (сообщения об ошибках входа,
# подсказки на экране пароля). Импорт на уровне модуля безопасен: i18n не
# тянет за собой тяжёлых зависимостей и не импортирует main.py, а локальные
# `from i18n import tr` внутри функций раньше приводили к NameError в тех
# ветках, где такой импорт забывали.
from i18n import tr


def _session_return_details() -> str:
    """Собирает короткий маркер вида «tty1, boot 1a2b3c4d» для journal."""
    details: list[str] = []
    vt = os.environ.get("XDG_VTNR", "").strip()
    if vt:
        details.append(f"tty{vt}")
    try:
        with open("/proc/sys/kernel/random/boot_id", encoding="utf-8") as fh:
            boot_id = fh.read().strip().split("-")[0]
        if boot_id:
            details.append(f"boot {boot_id}")
    except (OSError, ValueError):
        pass
    return ", ".join(details)


def _log_return_from_session() -> None:
    """
    Пишет в tty/journal строку о том, что экран входа поднялся заново.

    Это первая строка на tty после нажатия «Выход» в XFCE/KDE/GNOME. Когда
    в tty вместо меню остаётся «голый» login-prompt, такие строки (или их
    отсутствие) сразу отделяют «сломанный выход из DE» от «гриттер не
    перезапустился» — см. journalctl -b -u greetd.service.
    """
    try:
        from i18n import tr

        details = _session_return_details()
        print(tr("greetd_returned_from_session", details=details or "tty"), flush=True)
    except Exception:
        pass


def _explain_greetd_restart_failure() -> None:
    """
    Подсказка в stderr: почему после «Выхода» из DE можно оказаться в tty.

    greetd запускает команду из [default_session] под пользователем greeter
    через PAM. Если она падает (права на /opt/botyaradm или
    /var/lib/botyaradm, сломанный Python/curses, нет startx и т.п.), greetd
    завершается с ошибкой, а systemd после 5 быстрых падений оставляет юнит
    в failed (`start-limit-hit`) — VT отдаётся обычному getty.
    """
    try:
        from i18n import tr

        print(tr("greetd_restart_help"), file=sys.stderr)
    except Exception:
        pass


def _restart_greeter_process() -> None:
    """
    Перезапускает сам процесс гриттера через execv (не завершая его).

    Для режима greetd это важно: как только процесс гриттера заканчивается,
    greetd считает, что сессию так и не создали, пишет
    "greeter exited without creating a session" и сам выходит. systemd поднимает
    его снова, но после 5 быстрых падений сдаётся (start-limit-hit) и отдаёт
    VT обычному getty — человек видит голый login-prompt вместо меню.

    execv сохраняет PID и открытый сокет greetd ($GREETD_SOCK): для демона это
    всё тот же гриттер, поэтому лимит перезапусков не расходуется вовсе.
    """
    try:
        script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    except (IndexError, OSError):
        script = ""

    if not script or not os.path.isfile(script):
        return

    argv = [sys.executable, script, *sys.argv[1:]]
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except (OSError, ValueError):
        pass
    try:
        os.execv(sys.executable, argv)
    except OSError:
        return


def _hold_greeter(label: str) -> None:
    """
    Не даёт процессу гриттера завершиться в режиме greetd.

    Показывает причину, ждёт нажатия клавиши и перезапускает сам процесс
    (см. _restart_greeter_process), чтобы greetd не пришлось перезапускать
    упавший гриттер и тратить лимит systemd. Возврат из функции означает
    «перезапуститься не удалось» — тогда вызывающий код завершает работу.
    """
    try:
        from i18n import tr
    except Exception:
        return

    try:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            return
        print(f"\n{label}")
        print(tr("greetd_hold_press_key"), end="", flush=True)
        try:
            tty_file = open("/dev/tty", "rb", buffering=0)
        except OSError:
            tty_file = None
        try:
            if tty_file is not None:
                tty_file.read(1)
            else:
                sys.stdin.read(1)
        except (OSError, KeyboardInterrupt):
            pass
        finally:
            if tty_file is not None:
                try:
                    tty_file.close()
                except OSError:
                    pass
        print(flush=True)
    except Exception:
        return

    _restart_greeter_process()


def _local_user() -> str:
    """Имя пользователя, которому принадлежит текущий процесс."""
    try:
        from auth import get_current_username

        return get_current_username()
    except Exception:
        return os.environ.get("USER", "")


def _password_expiry_warning(username: str) -> str:
    """
    Предупреждение о просроченном пароле для главного меню.

    Причина «верный пароль не принимается нигде» должна быть видна ДО
    попытки запуска сессии: иначе пользователь видит только «неверный
    пароль» уже после старта DE/WM.
    """
    try:
        from auth import describe_account_state, get_account_state

        state = get_account_state(username)
        if state in ("password_expired", "account_expired", "locked", "no_password"):
            return describe_account_state(state, username)
    except Exception:
        pass
    return ""


def _local_fallback_allowed(session: "GreetdAuthSession") -> bool:
    """
    Можно ли проверить пароль локально, когда greetd-сессия «пропала».

    Разрешаем только при явных признаках потерянной сессии:
      • failure_kind == "stale" ("no session under configuration");
      • либо отказ, случившийся ДО отправки пароля (state == "error" и сессия
        ещё ни разу не просила ввод) — это не «неверный пароль», а
        сломанное состояние IPC/PAM.

    Проверка через локальный PAM даёт честный ответ, спасая от бесконечного
    «неверный пароль» на заведомо верном пароле. Неверный пароль при этом
    остаётся неверным — ложного входа не будет.
    """
    return session.failure_kind in ("stale", "error") or session.error_type in (
        "ipc_error",
        "",
    )


def _local_auth_failure_reason(username: str, answer: str) -> str:
    """
    Объясняет отказ локальной проверки пароля (menu.py зовёт это из формы).

    Повторно проверяет пароль через подробный API: интересна не только
    «правильность», но и состояние учётной записи (просрочен/заблокирован).
    """
    try:
        from auth import get_account_state, verify_password_result

        check = verify_password_result(username, answer)
        if check.ok:
            # Пароль верный, но вход всё равно не состоялся — значит дело в
            # состоянии учётной записи, а не в пароле.
            state = get_account_state(username)
            if state != "ok":
                from auth import describe_account_state

                return describe_account_state(state, username) or tr("pwd_invalid")
            return ""
        text = check.message(username)
        return text if text != tr("pwd_invalid") else tr("pwd_invalid")
    except Exception:
        return tr("pwd_invalid")


def _can_change_password(username: str) -> bool:
    """
    Может ли этот процесс сменить пароль указанному пользователю.

    PAM (unix_chkpwd) позволяет обычному пользователю проверять и менять
    только свой пароль; чужие — лишь root. В режиме greetd botyaradm
    работает от имени greeter, поэтому экран смены пароля там показывать
    бессмысленно: просроченный пароль всё равно меняет сам greetd в рамках
    PAM-сессии (worker.rs вызывает pam_chauthtok при PAM_NEW_AUTHTOK_REQD).
    """
    try:
        return os.geteuid() == 0 or username == _local_user()
    except Exception:
        return False


def _greetd_notice(require_password: bool) -> str | None:
    """
    Пояснение над полем пароля, если его запрашивает сам greetd.

    Пользователь выключил «Запрашивать пароль при входе», а форма всё равно
    появилась — значит в /etc/pam.d/greetd нет хука pam_nopasswd.py (его
    ставит greetd-install.sh). Вместо молчаливого вопроса объясняем это.
    """
    if require_password:
        return None
    try:
        from pathlib import Path

        pam_file = Path("/etc/pam.d/greetd")
        if pam_file.is_file() and "pam_nopasswd.py" in pam_file.read_text(
            encoding="utf-8", errors="replace"
        ):
            return None
    except Exception:
        pass
    return tr("pwd_greetd_hook_missing")


def _tty_hint() -> str:
    """Подсказка на экране пароля: куда ведёт Esc в режиме greetd."""
    try:
        from vt_utils import current_vt_number, pick_tty_target

        target = pick_tty_target(current_vt_number())
        if target is None:
            return tr("pwd_hints")
        return tr("pwd_hints_tty", vt=target)
    except Exception:
        return tr("pwd_hints")


def main(argv: list[str] | None = None) -> None:
    """Главная функция botyaradm."""
    raw_args = argv if argv is not None else sys.argv[1:]
    # Options are case-insensitive, while values (notably usernames) retain case.
    args: list[str] = []
    i = 0
    while i < len(raw_args):
        token = raw_args[i]
        if token.lower() == "--pointer" and i + 1 < len(raw_args):
            args.append(f"--pointer={raw_args[i + 1]}")
            i += 2
            continue
        if token.startswith("--") and "=" in token:
            opt, val = token.split("=", 1)
            args.append(opt.lower() + "=" + val)
        elif token.startswith("-"):
            args.append(token.lower())
        else:
            args.append(token)
        i += 1

    import argparse
    cli = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    cli.add_argument("-h", "--help", action="store_true")
    cli.add_argument("-v", "--version", action="store_true")
    cli.add_argument("-g", "--greetd", action="store_true")
    cli.add_argument("-n", "--no-autostart", action="store_true")
    cli.add_argument("-s", "--settings", action="store_true")
    cli.add_argument("-w", "--setup", "--wizard", action="store_true")
    cli.add_argument("-m", "--minimal", action="store_true")
    cli.add_argument("-c", "--config", action="store_true")
    cli.add_argument("-u", "--user")
    cli.add_argument("--password", action="store_true")
    cli.add_argument("--no-password", action="store_true")
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--uninstall", action="store_true")

    # Overrides
    cli.add_argument("-t", "--theme")
    cli.add_argument("-l", "--lang", "--language", dest="lang")
    cli.add_argument("--timeout", type=int)
    cli.add_argument("-e", "--launch", "--session", dest="launch")
    cli.add_argument("--power")
    cli.add_argument("-d", "--dry-run", action="store_true")
    cli.add_argument("--logo")
    cli.add_argument("--no-logo", action="store_true")
    cli.add_argument("--pointer")
    cli.add_argument("--border-style", dest="border_style")
    cli.add_argument("--no-borders", action="store_true")
    cli.add_argument("--no-hints", action="store_true")
    cli.add_argument("--no-status-bar", action="store_true")
    cli.add_argument("--no-greeting", action="store_true")
    cli.add_argument("--no-clear", action="store_true")
    cli.add_argument("--12h", dest="fmt_12h", action="store_true")
    cli.add_argument("--24h", dest="fmt_24h", action="store_true")
    cli.add_argument("--color", action="store_true")
    cli.add_argument("--no-color", "--monochrome", dest="no_color", action="store_true")

    # Info, lists & diagnostics
    cli.add_argument("--status", action="store_true")
    cli.add_argument("--doctor", action="store_true")
    cli.add_argument("--list-sessions", action="store_true")
    cli.add_argument("--list-themes", action="store_true")
    cli.add_argument("--list-users", action="store_true")
    cli.add_argument("--list-ascii", action="store_true")
    cli.add_argument("--preview-logo", nargs="?", const="__current__")
    cli.add_argument("--history", action="store_true")
    cli.add_argument("--config-path", action="store_true")
    cli.add_argument("--show-config", action="store_true")
    cli.add_argument("-j", "--json", action="store_true")

    # Configuration & maintenance
    cli.add_argument("--get")
    cli.add_argument("--set", action="append", default=[])
    cli.add_argument("--reset", action="store_true")
    cli.add_argument("--clear-history", action="store_true")
    cli.add_argument("--export-config")
    cli.add_argument("--import-config")
    cli.add_argument("--update", action="store_true")
    cli.add_argument("-y", "--yes", action="store_true")

    try:
        options, unknown_args = cli.parse_known_args(args)
    except SystemExit:
        raise SystemExit(2)

    if unknown_args:
        try:
            from settings import load_settings, settings_exists
            from i18n import SUPPORTED_LANGUAGES, set_language, tr
            lang_arg = options.lang.lower() if isinstance(options.lang, str) else None
            if lang_arg in SUPPORTED_LANGUAGES:
                set_language(lang_arg)
            else:
                set_language(load_settings().get("language") if settings_exists() else "en")
            print(tr("cli_unknown_options", options=" ".join(unknown_args)), file=sys.stderr)
            print(tr("cli_help"), file=sys.stderr)
        except Exception:
            print("botyaradm: unknown option(s): " + " ".join(unknown_args), file=sys.stderr)
            print("Try --help for usage.", file=sys.stderr)
        raise SystemExit(2)

    if options.help:
        try:
            from i18n import SUPPORTED_LANGUAGES, set_language, tr
            from settings import load_settings, settings_exists
            lang_arg = options.lang.lower() if isinstance(options.lang, str) else None
            if lang_arg in SUPPORTED_LANGUAGES:
                set_language(lang_arg)
            else:
                set_language(load_settings().get("language") if settings_exists() else "en")
            print(tr("cli_help"))
        except Exception:
            print("botyaradm: use --help to list available options")
        return
    if options.uninstall:
        from uninstaller import run_uninstaller
        sys.exit(run_uninstaller(args))

    force_wizard = options.setup
    no_autostart_flag = options.no_autostart
    force_password = options.password
    skip_password = options.no_password
    if options.version:
        import subprocess
        source_dir = os.path.dirname(os.path.abspath(__file__))
        try:
            version = subprocess.run(
                ["git", "-C", source_dir, "describe", "--tags", "--always", "--dirty"],
                check=True, capture_output=True, text=True, timeout=2,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            version = "development"
        print(f"botyaradm {version or 'development'}")
        return
    if options.check:
        import json as _json
        try:
            import curses  # noqa: F401
            curses_available = True
        except ImportError:
            curses_available = False
        tty_available = sys.stdin.isatty() and sys.stdout.isatty()
        if options.json:
            print(_json.dumps({"curses": curses_available, "tty": tty_available}, indent=2))
        else:
            print(f"botyaradm: curses={'available' if curses_available else 'unavailable'}; terminal={'TTY' if tty_available else 'not a TTY'}")
        return

    # ─── Импорты основных модулей ───
    try:
        from ascii_art import ASCII_LOGO_STYLE_IDS
        from auth import get_system_users, verify_password
        from cli_tools import (
            cmd_clear_history,
            cmd_config_path,
            cmd_doctor,
            cmd_export_config,
            cmd_get_setting,
            cmd_history,
            cmd_import_config,
            cmd_list_ascii,
            cmd_list_sessions,
            cmd_list_themes,
            cmd_list_users,
            cmd_power,
            cmd_preview_logo,
            cmd_reset_settings,
            cmd_set_settings,
            cmd_show_config,
            cmd_status,
            cmd_update,
            edit_settings_file,
            resolve_session_cli_arg,
            resolve_theme_cli_arg,
        )
        from config import (
            SETTINGS_FILE,
            POWER_OPTION_EXEC,
            SETTINGS_OPTION_EXEC,
            TTY_OPTION_EXEC,
        )
        from detector import detect_sessions, get_session_desktop_env, get_session_type
        from greetd_ipc import (
            GreetdAuthSession,
            GreetdError,
            has_greetd_socket,
            is_greetd_mode,
            was_session_launched_this_boot,
        )
        from history import get_last_used, sort_sessions
        from i18n import SUPPORTED_LANGUAGES, set_language, tr
        from launcher import execute_power_action, launch, launch_greetd
        from menu import (
            show_menu,
            show_password_prompt,
            show_power_menu,
            show_user_menu,
        )
        from minimal_ui import (
            AnsiPalette,
            run_minimal_session_loop,
            run_minimal_settings_menu,
            select_minimal_user,
            should_use_color,
            verify_minimal_password,
        )
        from settings import is_setup_completed, load_settings
        from settings_menu import run_settings_menu
        from tty_session import leave_greeter_to_tty, open_tty_session
        from setup_wizard import run_setup_wizard
        from themes import effective_theme_id, reset_tty_palette
        from tui_utils import BORDER_STYLE_IDS, clear_terminal
        from updater import restart_app
    except ImportError as e:
        import_error_text = f"[botyaradm] Ошибка импорта: {e}"
        print(import_error_text, file=sys.stderr)
        print(
            "[botyaradm] Проверь целостность файлов botyaradm и поддержку curses в Python.",
            file=sys.stderr,
        )
        if options.greetd or "--greetd" in args or os.environ.get("GREETD_SOCK", "").strip():
            _explain_greetd_restart_failure()
            _hold_greeter(import_error_text)
        else:
            print(
                "[botyaradm] Возвращаю управление в TTY.",
                file=sys.stderr,
            )
        return

    persisted_settings = load_settings()
    runtime_overrides: dict = {}

    if options.lang is not None:
        lang_low = options.lang.strip().lower()
        if lang_low not in SUPPORTED_LANGUAGES:
            print(
                f"botyaradm: unsupported language '{options.lang}' (available: {', '.join(SUPPORTED_LANGUAGES)})",
                file=sys.stderr,
            )
            raise SystemExit(2)
        runtime_overrides["language"] = lang_low

    if options.theme is not None:
        resolved_theme = resolve_theme_cli_arg(options.theme)
        if resolved_theme is None:
            print(
                f"botyaradm: unknown theme '{options.theme}' (try --list-themes)",
                file=sys.stderr,
            )
            raise SystemExit(2)
        runtime_overrides["theme"] = resolved_theme
        runtime_overrides["theme_schedule_enabled"] = False

    if options.timeout is not None:
        if not (0 <= options.timeout <= 300):
            print("botyaradm: --timeout must be between 0 and 300 seconds.", file=sys.stderr)
            raise SystemExit(2)
        runtime_overrides["auto_select_timeout"] = options.timeout
        if options.timeout == 0:
            no_autostart_flag = True

    if options.logo is not None:
        logo_low = options.logo.strip().lower()
        if logo_low not in ASCII_LOGO_STYLE_IDS:
            print(
                f"botyaradm: unknown logo style '{options.logo}' (available: {', '.join(ASCII_LOGO_STYLE_IDS)})",
                file=sys.stderr,
            )
            raise SystemExit(2)
        runtime_overrides["ascii_logo_style"] = logo_low
        runtime_overrides["show_ascii_logo"] = True

    if options.no_logo:
        runtime_overrides["show_ascii_logo"] = False

    if options.pointer is not None:
        ptr = options.pointer.strip()
        if not ptr or len(ptr) > 4:
            print("botyaradm: --pointer must be 1..4 characters.", file=sys.stderr)
            raise SystemExit(2)
        runtime_overrides["pointer_style"] = ptr

    if options.border_style is not None:
        bs_low = options.border_style.strip().lower()
        if bs_low not in BORDER_STYLE_IDS:
            print(
                f"botyaradm: unknown border style '{options.border_style}' (available: {', '.join(BORDER_STYLE_IDS)})",
                file=sys.stderr,
            )
            raise SystemExit(2)
        runtime_overrides["border_style"] = bs_low
        runtime_overrides["show_borders"] = True

    if options.no_borders:
        runtime_overrides["show_borders"] = False
    if options.no_hints:
        runtime_overrides["show_hints"] = False
    if options.no_status_bar:
        runtime_overrides["show_status_bar"] = False
    if options.no_greeting:
        runtime_overrides["show_greeting"] = False
    if options.fmt_12h and options.fmt_24h:
        print("botyaradm: --12h and --24h cannot be used together.", file=sys.stderr)
        raise SystemExit(2)
    if options.fmt_12h:
        runtime_overrides["time_format"] = "12h"
    elif options.fmt_24h:
        runtime_overrides["time_format"] = "24h"
    if options.color and options.no_color:
        print("botyaradm: --color and --no-color cannot be used together.", file=sys.stderr)
        raise SystemExit(2)

    color_mode = "always" if options.color else ("never" if options.no_color else "auto")
    user_settings = {**persisted_settings, **runtime_overrides}
    set_language(user_settings.get("language") or "en")
    pal = AnsiPalette(effective_theme_id(user_settings), enabled=should_use_color(color_mode))

    # ─── Команды управления, списков и настроек (работают в TTY и GUI) ───
    if options.config_path:
        raise SystemExit(cmd_config_path(options.json, pal))
    if options.config:
        raise SystemExit(edit_settings_file(SETTINGS_FILE))
    if options.show_config:
        raise SystemExit(cmd_show_config(persisted_settings, options.json, pal))
    if options.get is not None:
        raise SystemExit(cmd_get_setting(user_settings, options.get, options.json, pal))
    if options.set:
        users = get_system_users()
        raise SystemExit(cmd_set_settings(persisted_settings, options.set, users, options.json, options.dry_run, pal))
    if options.reset:
        users = get_system_users()
        raise SystemExit(cmd_reset_settings(users, options.yes, options.dry_run, pal))
    if options.export_config is not None:
        raise SystemExit(cmd_export_config(persisted_settings, options.export_config, pal))
    if options.import_config is not None:
        raise SystemExit(cmd_import_config(options.import_config, options.yes, options.dry_run, pal))
    if options.clear_history:
        raise SystemExit(cmd_clear_history(options.yes, options.dry_run, pal))
    if options.history:
        raise SystemExit(cmd_history(options.json, pal))
    if options.list_themes:
        raise SystemExit(cmd_list_themes(user_settings, options.json, pal))
    if options.list_ascii:
        raise SystemExit(cmd_list_ascii(user_settings, pal))
    if options.preview_logo is not None:
        raise SystemExit(cmd_preview_logo(options.preview_logo, user_settings, pal))
    if options.update:
        raise SystemExit(cmd_update(pal))
    if options.power is not None:
        raise SystemExit(cmd_power(options.power, options.yes, options.dry_run, pal))

    if options.list_users or options.list_sessions or options.status or options.doctor:
        users = get_system_users()
        sessions_raw = detect_sessions()
        sortable = [s for s in sessions_raw if s[1] != TTY_OPTION_EXEC]
        tty_entry = next((s for s in sessions_raw if s[1] == TTY_OPTION_EXEC), None)
        try:
            sortable = sort_sessions(sortable)
        except Exception:
            pass
        ordered_sessions = sortable + ([tty_entry] if tty_entry else [])
        try:
            last_used_exec = get_last_used()
        except Exception:
            last_used_exec = None

        if options.list_users:
            raise SystemExit(cmd_list_users(users, user_settings, options.json, pal))
        if options.list_sessions:
            raise SystemExit(cmd_list_sessions(ordered_sessions, user_settings, last_used_exec, options.json, pal))
        if options.status:
            raise SystemExit(cmd_status(user_settings, users, ordered_sessions, last_used_exec, options.json, pal))
        if options.doctor:
            raise SystemExit(cmd_doctor(user_settings, users, ordered_sessions, options.json, pal))

    if options.settings:
        users = get_system_users()
        sessions = detect_sessions()
        if options.minimal:
            run_minimal_settings_menu(
                users=users,
                persisted_settings=persisted_settings,
                available_sessions=sessions,
                color_mode=color_mode,
                lang_override=runtime_overrides.get("language"),
            )
        else:
            run_settings_menu(users=users, current_settings=user_settings, available_sessions=sessions)
        return

    # ─── Защита: не запускаем сессию внутри уже работающей графической сессии ───
    if (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and not options.dry_run:
        print(tr("cli_gui_running"))
        print(tr("cli_tty_only"))
        sys.exit(0)

    greetd_mode = bool(options.greetd or is_greetd_mode(args))
    if greetd_mode and not options.dry_run and not has_greetd_socket():
        print(tr("greetd_no_socket"), file=sys.stderr)
        sys.exit(1)

    # ─── Прямой запуск DE/WM (--launch / -e) ───
    if options.launch is not None:
        users = get_system_users()
        all_sessions = detect_sessions()
        chosen = resolve_session_cli_arg(options.launch, all_sessions)
        if chosen is None:
            print(
                pal.paint("error", f"botyaradm: session not found: {options.launch} (try --list-sessions)"),
                file=sys.stderr,
            )
            raise SystemExit(2)
        display_name, exec_cmd = chosen
        requested_user = options.user
        if requested_user:
            if requested_user not in users:
                print(f"[botyaradm] Unknown user: {requested_user}", file=sys.stderr)
                raise SystemExit(2)
            selected_user = requested_user
        else:
            default_user = str(user_settings.get("default_user", users[0]))
            selected_user = default_user if default_user in users else users[0]

        require_password = bool(user_settings.get("require_password", False))
        if force_password:
            require_password = True
        if skip_password:
            require_password = False

        if options.dry_run:
            if force_password and not verify_minimal_password(selected_user, verify_password, user_settings, color_mode=color_mode):
                raise SystemExit(1)
            stype = get_session_type(exec_cmd)
            print(pal.paint("success", f"[dry-run] Launch simulation for '{display_name}':"))
            print(f"  Command: {exec_cmd}")
            print(f"  Type:    {stype}")
            print(f"  User:    {selected_user}")
            print(f"  Greetd:  {greetd_mode}")
            if exec_cmd != TTY_OPTION_EXEC:
                print(f"  XDG env: {', '.join(get_session_desktop_env(exec_cmd, stype))}")
            return

        if greetd_mode:
            gs = GreetdAuthSession()
            try:
                auth_state = gs.begin(selected_user)
                if auth_state == "error" and not gs.retryable:
                    print(pal.paint("error", gs.failure_message()), file=sys.stderr)
                    raise SystemExit(1)
                if auth_state == "ready" and require_password:
                    if not verify_minimal_password(
                        selected_user,
                        verify_password,
                        user_settings,
                        color_mode=color_mode,
                        on_auth_failure=_local_auth_failure_reason,
                        offer_password_change=_can_change_password(selected_user),
                    ):
                        gs.cancel()
                        raise SystemExit(1)
                while gs.state in ("prompt_secret", "prompt_visible"):
                    is_vis = gs.state == "prompt_visible"
                    lbl = gs.prompt_text.rstrip(": ").strip() if is_vis else None

                    def _submit(_u: str, ans: str) -> bool:
                        try:
                            st = gs.submit(ans)
                        except GreetdError:
                            return False
                        return st in ("ready", "prompt_secret", "prompt_visible")

                    def _reason(_u: str, _ans: str) -> str:
                        if gs.password_expired:
                            return tr("auth_state_password_expired").format(user=selected_user)
                        return gs.failure_message()

                    ok_step = verify_minimal_password(
                        selected_user,
                        _submit,
                        user_settings,
                        color_mode=color_mode,
                        echo_input=is_vis,
                        prompt_label=lbl,
                        max_attempts=1,
                        on_auth_failure=_reason,
                        offer_password_change=_can_change_password(selected_user),
                    )
                    if not ok_step:
                        gs.cancel()
                        raise SystemExit(1)
                ok, launch_err = launch_greetd(gs, exec_cmd, display_name, username=selected_user)
                if not ok:
                    print(pal.paint("error", launch_err), file=sys.stderr)
                    raise SystemExit(1)
            finally:
                gs.close()
            return

        if require_password and not verify_minimal_password(
            selected_user,
            verify_password,
            user_settings,
            color_mode=color_mode,
            on_auth_failure=_local_auth_failure_reason,
            offer_password_change=_can_change_password(selected_user),
        ):
            raise SystemExit(1)
        launch(exec_cmd, display_name, username=selected_user)
        return

    # ─── Минималистичный цветной выбор DE/WM (-m / --minimal) ───
    if options.minimal:
        try:
            users = get_system_users()
        except Exception:
            users = []
        if not users:
            users = [os.environ.get("USER") or "user"]

        requested_user = options.user
        if requested_user:
            if requested_user not in users:
                print(f"botyaradm: user not found: {requested_user}", file=sys.stderr)
                raise SystemExit(2)
            selected_user = requested_user
        elif len(users) == 1:
            selected_user = users[0]
        elif bool(user_settings.get("ask_user_always", False)):
            chosen_u = select_minimal_user(users, user_settings, color_mode=color_mode)
            if chosen_u is None:
                return
            selected_user = chosen_u
        else:
            default_user = str(user_settings.get("default_user", users[0]))
            selected_user = default_user if default_user in users else users[0]

        require_password = bool(user_settings.get("require_password", False))
        if force_password:
            require_password = True
        if skip_password:
            require_password = False

        greetd_session: GreetdAuthSession | None = (
            GreetdAuthSession() if (greetd_mode and not options.dry_run) else None
        )
        try:
            if greetd_session is not None:
                try:
                    auth_state = greetd_session.begin(selected_user)
                except GreetdError as exc:
                    print(pal.paint("error", tr("greetd_auth_failed", user=selected_user, err=exc.description)), file=sys.stderr)
                    raise SystemExit(1)
                if auth_state == "error" and not greetd_session.retryable:
                    print(pal.paint("error", greetd_session.failure_message()), file=sys.stderr)
                    raise SystemExit(1)
                if auth_state == "ready" and require_password:
                    if not verify_minimal_password(
                        selected_user,
                        verify_password,
                        user_settings,
                        color_mode=color_mode,
                        on_auth_failure=_local_auth_failure_reason,
                        offer_password_change=_can_change_password(selected_user),
                    ):
                        greetd_session.cancel()
                        raise SystemExit(1)
                while greetd_session.state in ("prompt_secret", "prompt_visible"):
                    is_vis = greetd_session.state == "prompt_visible"
                    lbl = greetd_session.prompt_text.rstrip(": ").strip() if is_vis else None

                    def _submit(_u: str, ans: str, _gs=greetd_session) -> bool:
                        try:
                            st = _gs.submit(ans)
                        except GreetdError:
                            return False
                        return st in ("ready", "prompt_secret", "prompt_visible")

                    def _reason(_u: str, _ans: str, _gs=greetd_session) -> str:
                        if _gs.password_expired:
                            return tr("auth_state_password_expired").format(user=selected_user)
                        return _gs.failure_message()

                    ok_step = verify_minimal_password(
                        selected_user,
                        _submit,
                        user_settings,
                        color_mode=color_mode,
                        echo_input=is_vis,
                        prompt_label=lbl,
                        max_attempts=1,
                        on_auth_failure=_reason,
                        offer_password_change=_can_change_password(selected_user),
                    )
                    if not ok_step:
                        greetd_session.cancel()
                        raise SystemExit(1)
            elif require_password and not options.dry_run:
                if not verify_minimal_password(
                    selected_user,
                    verify_password,
                    user_settings,
                    color_mode=color_mode,
                    on_auth_failure=_local_auth_failure_reason,
                    offer_password_change=_can_change_password(selected_user),
                ):
                    raise SystemExit(1)

            raw_sessions = detect_sessions()
            tty_entry = next((s for s in raw_sessions if s[1] == TTY_OPTION_EXEC), None)
            sortable = [s for s in raw_sessions if s[1] != TTY_OPTION_EXEC]
            try:
                sortable = sort_sessions(sortable)
            except Exception:
                pass
            all_sessions = sortable + ([tty_entry] if tty_entry else [])
            try:
                last_used_exec = get_last_used()
            except Exception:
                last_used_exec = None

            exit_code = run_minimal_session_loop(
                users=users,
                selected_user=selected_user,
                persisted_settings=persisted_settings,
                runtime_overrides=runtime_overrides,
                all_sessions=all_sessions,
                last_used_exec=last_used_exec,
                greetd_session=greetd_session,
                dry_run=options.dry_run,
                color_mode=color_mode,
            )
            raise SystemExit(exit_code)
        finally:
            if greetd_session is not None:
                greetd_session.close()

    # Если в текущей загрузке ядра сессия уже запускалась (пользователь нажал
    # «Выход» / Logout в DE и вернулся в botyaradm) — отключаем автовыбор по таймеру.
    returned_from_session = was_session_launched_this_boot()

    # ─── Очистка экрана перед запуском (если не передан --no-clear) ───
    if not options.no_clear:
        clear_terminal()
    if returned_from_session and greetd_mode:
        # Возврат после «Выхода» из DE: строка в tty/journal подтверждает,
        # что гриттер действительно перезапустился.
        _log_return_from_session()

    greetd_session: GreetdAuthSession | None = GreetdAuthSession() if greetd_mode else None

    try:
        users = get_system_users()

        # ─── Шаг 1: Setup Wizard при первом запуске или --setup ───
        if force_wizard or not is_setup_completed():
            configured = run_setup_wizard(users, user_settings)
            if configured is None and greetd_session is not None:
                # Мастер отменён на экране входа: не выходим (иначе greetd
                # падает), а перезапускаем сам гриттер на чистый экран.
                clear_terminal()
                _hold_greeter(tr("greetd_wizard_cancelled"))
                return
            if configured is None:
                clear_terminal()
                return
            user_settings = configured
            set_language(user_settings.get("language"))

        # ─── Шаг 2: Обнаружение DE/WM ───
        all_sessions = detect_sessions()
        if not all_sessions:
            clear_terminal()
            print(tr("cli_no_sessions"), file=sys.stderr)
            if greetd_session is None:
                print(tr("cli_return_tty"), file=sys.stderr)
                return
            # В режиме greetd выходить нельзя — держим экран входа живым.
            _hold_greeter(tr("cli_no_sessions"))
            return

        tty_entry = None
        sortable = []
        for session in all_sessions:
            _name, exec_cmd = session
            if exec_cmd == TTY_OPTION_EXEC:
                tty_entry = session
            else:
                sortable.append(session)

        try:
            sortable = sort_sessions(sortable)
        except Exception:
            pass

        all_sessions = sortable + [tty_entry] if tty_entry is not None else sortable

        try:
            last_used_exec = get_last_used()
        except Exception:
            last_used_exec = None

        def _filter_sessions(
            raw_sessions: list[tuple[str, str]],
            settings_dict: dict,
        ) -> list[tuple[str, str]]:
            hidden = set(settings_dict.get("hidden_sessions", []))
            if not hidden:
                return raw_sessions
            filtered = [
                (name, cmd)
                for name, cmd in raw_sessions
                if cmd not in hidden
            ]
            if filtered:
                return filtered
            # Если скрыты все пункты (или DE/WM не осталось) — оставляем TTY
            tty_only = [s for s in raw_sessions if s[1] == TTY_OPTION_EXEC]
            return tty_only if tty_only else raw_sessions

        # ─── Шаг 3 & 4: Выбор пользователя + Авторизация + Главное меню ───
        is_first_menu_show = True
        menu_error = ""
        expiry_warned_for: set[str] = set()

        while True:
            theme_id = effective_theme_id(user_settings)
            ask_user_always = bool(user_settings.get("ask_user_always", False))
            require_password = bool(user_settings.get("require_password", False))
            if force_password:
                require_password = True
            if skip_password:
                require_password = False
            requested_user = options.user

            # Выбор пользователя
            if requested_user:
                if requested_user not in users:
                    print(f"[botyaradm] Unknown user: {requested_user}", file=sys.stderr)
                    return
                selected_user = requested_user
            elif len(users) == 1:
                selected_user = users[0]
            elif ask_user_always:
                chosen_user = show_user_menu(
                    users=users,
                    theme_id=theme_id,
                    default_user=str(user_settings.get("default_user", users[0])),
                    user_settings=user_settings,
                )
                if chosen_user is None:
                    if greetd_session is not None:
                        is_first_menu_show = False
                        continue
                    clear_terminal()
                    return
                selected_user = chosen_user
            else:
                default_user = str(user_settings.get("default_user", users[0]))
                selected_user = default_user if default_user in users else users[0]

            if selected_user not in expiry_warned_for:
                expiry_warned_for.add(selected_user)
                warning = _password_expiry_warning(selected_user)
                if warning and not menu_error:
                    menu_error = warning

            # Объяснение, почему Esc не смог увести в TTY. Живёт между
            # попытками входа: показывается прямо над полем пароля — иначе
            # человек видит ту же форму ввода и решает, что Esc «не работает».
            if "leave_notice" not in locals():
                leave_notice = ""

            # Авторизация: через greetd IPC (если активен greetd) или локально PAM / su
            if greetd_session is not None:
                # Esc на экране входа означает «выйти в настоящий TTY», а не
                # «показать ту же форму пароля снова» (см. tty_session.py).
                leave_to_tty_requested = False
                # Сколько раз мы уже спасали вход локальной проверкой пароля.
                # Ограничение не даёт зациклиться, если greetd сломан совсем:
                # иначе «локально верный пароль → новый begin → снова stale»
                # крутился бы бесконечно.
                local_fallbacks_left = 2

                def _request_tty_leave() -> None:
                    nonlocal leave_to_tty_requested
                    leave_to_tty_requested = True

                try:
                    auth_state = greetd_session.begin(selected_user)
                except GreetdError as exc:
                    # Без greetd-сессии гриттер бесполезен: не уходим в голый
                    # tty, а объясняем причину и перезапускаем экран входа.
                    _hold_greeter(
                        tr("greetd_auth_failed", user=selected_user, err=exc.description)
                    )
                    return

                if auth_state == "error" and not greetd_session.retryable:
                    # Причина известна точно (пароль просрочен / учётка
                    # заблокирована / сломан IPC) — показываем её, а не сухое
                    # «ошибка авторизации».
                    _hold_greeter(greetd_session.failure_message())
                    return

                # Если PAM в greetd беспарольный (ready сразу), но в настройках
                # botyaradm явно включён запрос пароля — проверяем через локальный PAM.
                if auth_state == "ready" and require_password:
                    theme_id = effective_theme_id(user_settings)
                    authenticated = show_password_prompt(
                        username=selected_user,
                        theme_id=theme_id,
                        verify_fn=verify_password,
                        user_settings=user_settings,
                        on_auth_failure=_local_auth_failure_reason,
                        offer_password_change=_can_change_password(selected_user),
                        tty_hint=_tty_hint(),
                        on_escape=_request_tty_leave,
                    )
                    if not authenticated:
                        greetd_session.cancel()
                        leave_to_tty_requested = True

                auth_cancelled = False
                while not leave_to_tty_requested and greetd_session.state in (
                    "prompt_secret",
                    "prompt_visible",
                ):
                    is_visible = greetd_session.state == "prompt_visible"
                    raw_label = greetd_session.prompt_text.rstrip(": ").strip()
                    custom_label = raw_label if (is_visible and raw_label) else None

                    def _verify_via_greetd(_username: str, answer: str) -> bool:
                        try:
                            st = greetd_session.submit(answer)
                        except GreetdError:
                            return False
                        # PAM мог попросить ещё один ответ (например, «Retype
                        # new password:» после смены просроченного пароля) —
                        # тогда форма просто продолжает запрос.
                        return st in ("ready", "prompt_secret", "prompt_visible")

                    def _verify_answer(_username: str, answer: str) -> bool:
                        """
                        Отправляет ответ в greetd; если PAM-сессия уже
                        разобрана («no session under configuration»), пароль
                        всё равно проверяем локально — чтобы не застрять в
                        бесконечном «неверный пароль» на живом пароле.
                        """
                        if not _verify_via_greetd(_username, answer):
                            nonlocal local_fallbacks_left
                            if local_fallbacks_left <= 0:
                                return False
                            if not _local_fallback_allowed(greetd_session):
                                return False
                            if not verify_password(_username, answer):
                                return False
                            local_fallbacks_left -= 1
                            # Пароль верный, а PAM-сессия greetd уже разобрана —
                            # готовим новую, чтобы сессию можно было запустить.
                            try:
                                greetd_session.begin(_username)
                            except GreetdError:
                                pass
                            return True
                        return True

                    def _greetd_failure_reason(_username: str, _answer: str) -> str:
                        if greetd_session.password_expired:
                            template = tr("auth_state_password_expired")
                            try:
                                return template.format(user=selected_user)
                            except (KeyError, ValueError):
                                return template
                        return greetd_session.failure_message()

                    theme_id = effective_theme_id(user_settings)
                    step_ok = show_password_prompt(
                        username=selected_user,
                        theme_id=theme_id,
                        verify_fn=_verify_answer,
                        user_settings=user_settings,
                        echo_input=is_visible,
                        prompt_label=custom_label,
                        on_auth_failure=_greetd_failure_reason,
                        offer_password_change=_can_change_password(selected_user),
                        tty_hint=_tty_hint(),
                        on_escape=_request_tty_leave,
                        notice=leave_notice or _greetd_notice(require_password),
                    )
                    if not step_ok:
                        greetd_session.cancel()
                        auth_cancelled = True
                        break

                if leave_to_tty_requested:
                    ok_tty, tty_err = leave_greeter_to_tty(greetd_session, selected_user)
                    if ok_tty:
                        return
                    # Не вышло переключить консоль — объясняем причину прямо
                    # над полем пароля (см. notice= ниже), а не молча
                    # показываем ту же самую форму ввода.
                    leave_notice = tty_err or tr("tty_no_console")
                    is_first_menu_show = False
                    continue

                if auth_cancelled:
                    is_first_menu_show = False
                    continue
            elif require_password:
                theme_id = effective_theme_id(user_settings)
                authenticated = show_password_prompt(
                    username=selected_user,
                    theme_id=theme_id,
                    verify_fn=verify_password,
                    user_settings=user_settings,
                    on_auth_failure=_local_auth_failure_reason,
                    offer_password_change=_can_change_password(selected_user),
                )
                if not authenticated:
                    clear_terminal()
                    # Вне greetd Esc — это выход из приложения обратно в
                    # вызывающий TTY (а не повторная отрисовка меню).
                    return

            # ─── Шаг 5: Главное меню ([w] Настройки, [p] Питание) ───
            reauthenticate_needed = False
            while True:
                theme_id = effective_theme_id(user_settings)
                visible_sessions = _filter_sessions(all_sessions, user_settings)
                can_autostart = (
                    is_first_menu_show
                    and not returned_from_session
                    and not no_autostart_flag
                )
                result = show_menu(
                    sessions=visible_sessions,
                    last_used_exec=last_used_exec,
                    username=selected_user,
                    theme_id=theme_id,
                    user_settings=user_settings,
                    allow_autostart=can_autostart,
                    error_msg=menu_error,
                )
                is_first_menu_show = False
                menu_error = ""

                if result is None:
                    if greetd_session is not None:
                        # Esc / q в главном меню: как и на экране пароля, это
                        # выход в настоящий TTY, а не повторная авторизация
                        # (иначе пользователь снова видел форму пароля).
                        greetd_session.cancel()
                        ok_tty, tty_err = leave_greeter_to_tty(
                            greetd_session, selected_user
                        )
                        if ok_tty:
                            return
                        menu_error = tty_err or ""
                        continue
                    if not options.no_clear:
                        clear_terminal()
                    return

                display_name, exec_cmd = result

                if exec_cmd == SETTINGS_OPTION_EXEC:
                    # [w] — полноценное меню настроек (не мастер настройки).
                    persisted_settings = run_settings_menu(
                        users=users,
                        current_settings=persisted_settings,
                        available_sessions=all_sessions,
                    )
                    user_settings = {**persisted_settings, **runtime_overrides}
                    set_language(user_settings.get("language"))

                    # Автоперезапуск после успешного обновления (git pull изменил файлы).
                    if user_settings.pop("__restart__", False):
                        if greetd_session is not None:
                            greetd_session.close()
                        reset_tty_palette()
                        clear_terminal()
                        if not restart_app():
                            print(tr("cli_restart_failed"), file=sys.stderr)
                            if greetd_session is not None:
                                _hold_greeter(tr("cli_restart_failed"))
                                continue
                        return

                    theme_id = effective_theme_id(user_settings)
                    continue

                if exec_cmd == POWER_OPTION_EXEC:
                    # [p] — меню управления питанием (перезагрузка / выключение / сон).
                    power_err = ""
                    while True:
                        theme_id = effective_theme_id(user_settings)
                        action = show_power_menu(
                            theme_id=theme_id,
                            user_settings=user_settings,
                            error_msg=power_err,
                        )
                        if action is None:
                            break
                        ok, power_err = execute_power_action(action)
                        if ok:
                            if action in ("reboot", "poweroff"):
                                if greetd_session is not None:
                                    greetd_session.close()
                                return
                            # После выхода из сна возвращаемся в главное меню
                            break
                    continue

                # ─── Шаг 6: Запуск выбранной сессии ───
                if greetd_session is not None and exec_cmd == TTY_OPTION_EXEC:
                    # «Продолжить в TTY» — это настоящая консоль: greetd
                    # создаёт новую PAM-сессию выбранного пользователя и
                    # запускает его login-shell на свободном VT.
                    ok_tty, tty_err = open_tty_session(
                        greetd_session, selected_user, display_name=display_name
                    )
                    if ok_tty:
                        return
                    menu_error = tty_err or ""
                    continue

                if greetd_session is not None:
                    ok, launch_err = launch_greetd(
                        greetd_session,
                        exec_cmd,
                        display_name,
                        username=selected_user,
                    )
                    if ok:
                        return
                    menu_error = launch_err
                    # Если сессия greetd сбросилась при ошибке старта — переоткрываем её
                    if greetd_session.state != "ready":
                        try:
                            re_state = greetd_session.begin(selected_user)
                        except GreetdError:
                            re_state = "error"
                        if re_state != "ready":
                            reauthenticate_needed = True
                            break
                    continue

                launch(exec_cmd, display_name, username=selected_user)

                # Если launch() вернулся (TTY option) — экран уже очищен
                clear_terminal()
                return

            if not reauthenticate_needed:
                break

    except KeyboardInterrupt:
        reset_tty_palette()
        clear_terminal()
        if greetd_session is not None:
            # Ctrl+C на экране входа не должен «выключать» гриттер:
            # иначе greetd падает и VT отдаётся getty.
            _explain_greetd_restart_failure()
            _hold_greeter(tr("greetd_interrupted"))
        return
    except Exception as e:
        reset_tty_palette()
        clear_terminal()
        print(tr("cli_error", err=e), file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        if greetd_session is None:
            print(tr("cli_return_tty"), file=sys.stderr)
        else:
            _explain_greetd_restart_failure()
            _hold_greeter(tr("cli_error", err=e))
        return
    finally:
        if greetd_session is not None:
            greetd_session.close()
        reset_tty_palette()


if __name__ == "__main__":
    main()
