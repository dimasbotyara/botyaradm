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


def main(argv: list[str] | None = None) -> None:
    """Главная функция botyaradm."""
    args = argv if argv is not None else sys.argv[1:]

    # ─── CLI-справка (-h / --help) — доступна откуда угодно ───
    if "-h" in args or "--help" in args:
        try:
            from i18n import set_language, tr
            from settings import load_settings
            set_language(load_settings().get("language"))
            print(tr("cli_help"))
        except Exception:
            print(
                "Usage: python3 main.py [--greetd] [--no-autostart] [--setup] [--uninstall] [--help]"
            )
        sys.exit(0)

    # ─── Полное удаление (--uninstall) — доступно и из GUI-терминала, и из TTY ───
    if "--uninstall" in args:
        from uninstaller import run_uninstaller
        sys.exit(run_uninstaller(args))

    force_wizard = "--setup" in args or "--wizard" in args or "-s" in args
    no_autostart_flag = "--no-autostart" in args or "-n" in args
    force_password = "--password" in args
    skip_password = "--no-password" in args
    if "--version" in args or "-V" in args:
        print("botyaradm 1.0")
        return
    if "--check" in args:
        try:
            import curses
            curses_available = True
        except ImportError:
            curses_available = False
        tty_available = sys.stdin.isatty() and sys.stdout.isatty()
        print(f"botyaradm: curses={'available' if curses_available else 'unavailable'}; terminal={'TTY' if tty_available else 'not a TTY'}")
        return

    # ─── Защита: не запускаемся внутри графической сессии ───
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        try:
            from i18n import set_language, tr
            from settings import load_settings
            set_language(load_settings().get("language"))
            print(tr("cli_gui_running"))
            print(tr("cli_tty_only"))
        except Exception:
            print("[botyaradm] Графическая сессия уже запущена!")
            print("[botyaradm] botyaradm предназначен для запуска из TTY.")
        sys.exit(0)

    # ─── Импорты внутри main() ───
    try:
        from auth import get_system_users, verify_password
        from config import (
            POWER_OPTION_EXEC,
            SETTINGS_OPTION_EXEC,
            TTY_OPTION_EXEC,
        )
        from detector import detect_sessions
        from greetd_ipc import (
            GreetdAuthSession,
            GreetdError,
            has_greetd_socket,
            is_greetd_mode,
            was_session_launched_this_boot,
        )
        from history import get_last_used, sort_sessions
        from i18n import set_language, tr
        from launcher import execute_power_action, launch, launch_greetd
        from menu import (
            show_menu,
            show_password_prompt,
            show_power_menu,
            show_user_menu,
        )
        from settings import is_setup_completed, load_settings
        from settings_menu import run_settings_menu
        from setup_wizard import run_setup_wizard
        from themes import effective_theme_id, reset_tty_palette
        from tui_utils import clear_terminal
        from updater import restart_app
    except ImportError as e:
        import_error_text = f"[botyaradm] Ошибка импорта: {e}"
        print(import_error_text, file=sys.stderr)
        print(
            "[botyaradm] Проверь целостность файлов botyaradm и поддержку curses в Python.",
            file=sys.stderr,
        )
        # is_greetd_mode() мог не импортироваться — проверяем флаг напрямую.
        if "--greetd" in args or os.environ.get("GREETD_SOCK", "").strip():
            _explain_greetd_restart_failure()
            _hold_greeter(import_error_text)
        else:
            print(
                "[botyaradm] Возвращаю управление в TTY.",
                file=sys.stderr,
            )
        return

    user_settings = load_settings()
    set_language(user_settings.get("language"))

    greetd_mode = is_greetd_mode(args)
    if greetd_mode and not has_greetd_socket():
        print(tr("greetd_no_socket"), file=sys.stderr)
        sys.exit(1)

    # Если в текущей загрузке ядра сессия уже запускалась (пользователь нажал
    # «Выход» / Logout в DE и вернулся в botyaradm) — отключаем автовыбор по таймеру.
    returned_from_session = was_session_launched_this_boot()

    # ─── Очистка экрана перед запуском (всегда включена) ───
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

        while True:
            theme_id = effective_theme_id(user_settings)
            ask_user_always = bool(user_settings.get("ask_user_always", False))
            require_password = bool(user_settings.get("require_password", False))
            if force_password:
                require_password = True
            if skip_password:
                require_password = False
            requested_user = next((a.split("=", 1)[1] for a in args if a.startswith("--user=")), None)
            if "--user" in args:
                user_index = args.index("--user")
                if user_index + 1 < len(args):
                    requested_user = args[user_index + 1]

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

            # Авторизация: через greetd IPC (если активен greetd) или локально PAM / su
            if greetd_session is not None:
                try:
                    auth_state = greetd_session.begin(selected_user)
                except GreetdError as exc:
                    clear_terminal()
                    _hold_greeter(
                        tr("greetd_auth_failed", user=selected_user, err=exc.description)
                    )
                    return

                if auth_state == "error":
                    clear_terminal()
                    err_text = tr(
                        "greetd_auth_failed",
                        user=selected_user,
                        err=greetd_session.error_text,
                    )
                    print(err_text, file=sys.stderr)
                    _hold_greeter(err_text)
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
                    )
                    if not authenticated:
                        greetd_session.cancel()
                        is_first_menu_show = False
                        continue

                auth_cancelled = False
                while greetd_session.state in ("prompt_secret", "prompt_visible"):
                    is_visible = greetd_session.state == "prompt_visible"
                    raw_label = greetd_session.prompt_text.rstrip(": ").strip()
                    custom_label = raw_label if (is_visible and raw_label) else None

                    def _verify_via_greetd(_username: str, answer: str) -> bool:
                        try:
                            st = greetd_session.submit(answer)
                        except GreetdError:
                            return False
                        if st in ("ready", "prompt_secret", "prompt_visible"):
                            return True
                        try:
                            greetd_session.begin(selected_user)
                        except GreetdError:
                            pass
                        return False

                    theme_id = effective_theme_id(user_settings)
                    step_ok = show_password_prompt(
                        username=selected_user,
                        theme_id=theme_id,
                        verify_fn=_verify_via_greetd,
                        user_settings=user_settings,
                        echo_input=is_visible,
                        prompt_label=custom_label,
                    )
                    if not step_ok:
                        greetd_session.cancel()
                        auth_cancelled = True
                        break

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
                )
                if not authenticated:
                    clear_terminal()
                    if greetd_session is not None:
                        # greetd owns the VT; cancellation must leave its greeter alive.
                        _hold_greeter(tr("greetd_auth_cancelled"))
                        continue
                    # Outside greetd ESC means leave the application and return
                    # control to the caller's TTY shell, not redraw the app menu.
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
                        greetd_session.cancel()
                        reauthenticate_needed = True
                        break
                    clear_terminal()
                    return

                display_name, exec_cmd = result

                if exec_cmd == SETTINGS_OPTION_EXEC:
                    # [w] — полноценное меню настроек (не мастер настройки).
                    user_settings = run_settings_menu(
                        users=users,
                        current_settings=user_settings,
                        available_sessions=all_sessions,
                    )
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
