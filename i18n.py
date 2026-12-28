"""
i18n.py — Локализация интерфейса botyaradm (Русский / English).

Нулевые внешние зависимости и нулевые локальные импорты (чтобы избежать
циклических импортов с config/themes/settings/menu).
"""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES: tuple[str, ...] = ("ru", "en")
DEFAULT_LANGUAGE: str = "ru"

LANGUAGE_NAMES: dict[str, str] = {
    "ru": "Русский",
    "en": "English",
}

LANGUAGE_OPTIONS: list[tuple[str, str, str]] = [
    ("ru", "Русский", "Русский интерфейс"),
    ("en", "English", "English interface"),
]

_current_language: str = DEFAULT_LANGUAGE


def get_language() -> str:
    """Возвращает текущий активный код языка ('ru' или 'en')."""
    return _current_language


def set_language(lang: str | None) -> str:
    """Устанавливает текущий активный язык (с откатом на DEFAULT_LANGUAGE)."""
    global _current_language
    if isinstance(lang, str) and lang in SUPPORTED_LANGUAGES:
        _current_language = lang
    else:
        _current_language = DEFAULT_LANGUAGE
    return _current_language


def _resolve_lang(lang: str | None) -> str:
    if isinstance(lang, str) and lang in SUPPORTED_LANGUAGES:
        return lang
    return _current_language


def plural(
    n: int,
    ru_one: str,
    ru_few: str,
    ru_many: str,
    en_one: str,
    en_other: str,
    lang: str | None = None,
) -> str:
    """Возвращает корректную форму существительного для текущего языка."""
    active = _resolve_lang(lang)
    if active == "en":
        return en_one if abs(n) == 1 else en_other
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 19:
        return ru_many
    if n1 == 1:
        return ru_one
    if 2 <= n1 <= 4:
        return ru_few
    return ru_many


def get_last_marker(lang: str | None = None) -> str:
    """Короткий маркер последней запущенной сессии."""
    return "*last" if _resolve_lang(lang) == "en" else "*посл."


def get_tty_option_name(lang: str | None = None) -> str:
    """Отображаемое название пункта возврата в TTY."""
    return "Continue to TTY" if _resolve_lang(lang) == "en" else "Продолжить в TTY"


def get_pointer_styles(lang: str | None = None) -> list[tuple[str, str]]:
    """Локализованный список вариантов указателя выбранного пункта."""
    if _resolve_lang(lang) == "en":
        return [
            (">>", "Classic double (>>)"),
            (">", "Single (>)"),
            ("->", "ASCII arrow (->)"),
            ("=>", "Double arrow (=>)"),
            ("*", "Asterisk (*)"),
            ("::", "Double colon (::)"),
            ("#", "Hash (#)"),
            ("»", "Unicode guillemet (»)"),
            ("▸", "Unicode triangle (▸)"),
            ("➜", "Bold Unicode arrow (➜)"),
            ("•", "Unicode bullet (•)"),
        ]
    return [
        (">>", "Классический двойной (>>)"),
        (">", "Одинарный (>)"),
        ("->", "Стрелка ASCII (->)"),
        ("=>", "Двойная стрелка (=>)"),
        ("*", "Звёздочка (*)"),
        ("::", "Двоеточие (::)"),
        ("#", "Решётка (#)"),
        ("»", "Двойная стрелка Unicode (»)"),
        ("▸", "Треугольник Unicode (▸)"),
        ("➜", "Жирная стрелка Unicode (➜)"),
        ("•", "Точка Unicode (•)"),
    ]


# ─── Словарь переводов ───────────────────────────────────────────────────────

_TRANSLATIONS: dict[str, dict[str, str]] = {
    "ru": {
        # Общие
        "term_too_small": "botyaradm: терминал слишком мал",
        "setup_term_too_small": "botyaradm Setup: терминал слишком мал",
        "yes": "Да",
        "no": "Нет",
        "on": "Вкл",
        "off": "Выкл",
        "sec_short": "{n} сек",
        "all_shown": "Все показаны",
        "hidden_n": "Скрыто: {n}",
        "hidden_n_of_m": "Скрыто: {n}/{m}",
        "hidden_n_plus_rand": "Скрыто: {n} + случ.",
        "hidden_rand_only": "Скрыты случайные",
        "status_hidden": "Скрыто",
        "status_via_filter": "Через фильтр",
        "status_visible": "Видно",
        "empty_search": "   Ничего не найдено — измени запрос или нажми Esc",
        "found_count": " /{query}_   найдено: {count}",
        "system_user": "Системный пользователь",

        # Главное меню (menu.py)
        "menu_status_user": " [*] {time}  |  Пользователь: {user}  |  {count} {sessions_word}",
        "menu_choose_de": "Выбери DE/WM",
        "menu_autostart_line": " [!] Автозапуск \"{name}\" через {secs} сек... {bar}",
        "menu_autostart_cancel_hint": "     Нажми любую клавишу для отмены",
        "menu_autostart_cancelled": " [i] Автозапуск отменён. Выбери сессию вручную.",
        "menu_hints_full": " [Up/Down,j/k] Выбор [1-9] Старт [w] Настройки [p] Питание [q] TTY",
        "menu_hints_short": " [Up/Down] Выбор [1-9] [w] Настр. [p] Питание [q] TTY",
        "menu_settings_label": "Настройки",
        "menu_power_label": "Питание",

        # Выбор пользователя (menu.py)
        "user_menu_heading": "Выбери пользователя для входа:",
        "user_menu_list_title": "Пользователи",
        "user_menu_hints": " [Up/Down,j/k] [1-9] Быстро  [PgUp/PgDn] Стр.  [Enter] Далее  [q] TTY",

        # Пароль (menu.py)
        "pwd_short": "Пароль:",
        "pwd_heading": "Авторизация пользователя: {user}",
        "pwd_box_title": "Введи пароль",
        "pwd_prompt": "  Пароль: ",
        "pwd_checking": " [*] Проверка пароля...",
        "pwd_hints": " [Enter] Войти  [Backspace] Стереть  [Esc] Назад в TTY",
        "pwd_invalid": "Неверный пароль. Попробуй ещё раз.",
        "pwd_enter_tty": "Нажми Esc ещё раз, чтобы открыть TTY…",
        "pwd_enter_tty_esc": " [Esc] Войти в TTY (tty{vt})",
        "pwd_greetd_hook_missing": (
            "Пароль запрашивает greetd, а не botyaradm: настройка «Запрашивать пароль» "
            "выключена, но в /etc/pam.d/greetd нет хука. Запустите greetd-install.sh ещё раз."
        ),
        "pwd_hints_tty": " [Enter] Войти  [Esc] В TTY (tty{vt})  [F2] Сменить пароль",

        # Причины отказа при входе (auth.py / greetd_ipc.py)
        "auth_state_password_expired": (
            "Пароль пользователя {user} верный, но ПРОСРОЧЕН.\n"
            "  Пока пароль не сменён, PAM отказывает во всех входах сразу:\n"
            "  и в дисплей-менеджере, и по SSH (SSH без TTY не может\n"
            "  предложить сменить пароль), и в консоли.\n"
            "  Это и есть случай «верный пароль не принимается нигде».\n"
            "  Исправить: [F2] на экране входа — смена пароля здесь же;\n"
            "  из-под root: chage -d $(date +%Y-%m-%d) {user}  (или passwd {user})."
        ),
        "auth_state_account_expired": (
            "Учётная запись пользователя {user} истекла (срок действия аккаунта,\n"
            "  параметр `chage -E`). Пароль при этом может быть верным.\n"
            "  Исправить из-под root: chage -E -1 {user}   (снять срок действия)"
        ),
        "auth_state_locked": (
            "Учётная запись пользователя {user} ЗАБЛОКИРОВАНА.\n"
            "  Пароль верный, но вход запрещён. Из-под root: passwd -u {user}\n"
            "  (убери «!» перед хэшем в /etc/shadow). Проверь также pam_faillock\n"
            "  после серии неудачных попыток: faillock --user {user} --reset"
        ),
        "auth_state_no_password": (
            "У пользователя {user} вообще нет пароля (в /etc/shadow пустое поле).\n"
            "  По SSH и в dm такой вход запрещён. Задай пароль: passwd {user}"
        ),
        "auth_state_unavailable": (
            "Не удалось проверить пароль пользователя {user}: подсистема PAM\n"
            "  сообщает о сбое, а не о неверном пароле. Проверь /etc/pam.d/login\n"
            "  и строки модулей pam_unix в /etc/pam.d/."
        ),
        "greetd_auth_expired": (
            "Пароль верный, но просрочен — greetd/PAM требует его сменить.\n"
            "  Пока пароль не сменён, вход не состоится ни здесь, ни по SSH.\n"
            "  Смени пароль на экране входа [F2] или из-под root: passwd <пользователь>"
        ),
        "greetd_auth_locked": (
            "Учётная запись заблокирована. Разблокируй из-под root:\n"
            "  passwd -u <пользователь>   (и проверь faillock --user <пользователь>)"
        ),
        "greetd_auth_stale": (
            "PAM-сессия greetd больше не активна («no session under configuration»),\n"
            "  а ошибка выше относилась к предыдущей попытке. Экран входа начнёт\n"
            "  вход заново — пароль не при чём."
        ),

        # Смена пароля (menu.py / password_change.py)
        "pwd_change_short": "Сменить пароль",
        "pwd_change_heading": "Смена пароля: {user}",
        "pwd_change_box_title": "Новый пароль",
        "pwd_change_old_label": "Текущий пароль",
        "pwd_change_new_label": "Новый пароль",
        "pwd_change_again_label": "Повтор нового",
        "pwd_change_rules_hint": " Требования к паролю проверяет PAM (pam_pwquality/cracklib)",
        "pwd_change_hints": " [Tab] Поле  [Enter] Далее/Сменить  [Esc] Назад",
        "pwd_change_checking": " [*] Меняю пароль...",
        "pwd_change_empty": "Пароль не может быть пустым.",
        "pwd_change_same": "Новый пароль совпадает с текущим.",
        "pwd_change_mismatch": "Пароли не совпадают. Введи новый ещё раз.",
        "pwd_change_weak": "PAM отклонил пароль: он слишком простой или не проходит проверку качества.",
        "pwd_change_wrong_old": "Текущий пароль неверен.",
        "pwd_change_not_expired": "Пароль не просрочен — менять его через этот экран не нужно.",
        "pwd_change_denied_other_user": (
            "Чужой пароль может сменить только root — в greetd это делает сам greetd"
        ),
        "pwd_change_failed": "Не удалось сменить пароль: {err}",
        "pwd_change_no_tool": "Утилита passwd не найдена, а libpam недоступна.",
        "pwd_change_done": "Пароль изменён. Войди с новым паролем.",

        # Выход в TTY (vt_utils.py / tty_session.py)
        "tty_session_name": "TTY (оболочка входа)",
        "tty_switch_blocked": (
            "Не удалось переключить консоль на tty{vt}: VT перехвачен графической\n"
            "  сессией или у процесса нет прав. Нажми Ctrl+Alt+F2 (или F3…F6), чтобы\n"
            "  перейти в текстовую консоль вручную; вернуться — Ctrl+Alt+F1."
        ),
        "tty_no_console": (
            "Настоящая консоль недоступна: система работает без виртуальных\n"
            "  терминалов (контейнер/последовательная консоль). Переключись в TTY\n"
            "  через Ctrl+Alt+F2…F6 или подключись по SSH."
        ),
        "tty_manual_hint": (
            "[botyaradm] Чтобы попасть в настоящий TTY, нажми Ctrl+Alt+F2 (F3…F6).\n"
            "[botyaradm] Вернуться на экран входа — Ctrl+Alt+F1."
        ),
        "tty_exec_failed": "Не удалось запустить оболочку {shell}: {err}",
        "greetd_tty_switch_failed": "[botyaradm] Не удалось перейти в TTY: {err}",
        "greetd_esc_hint": (
            "[botyaradm] Esc на экране входа ведёт в настоящий TTY (tty{vt}).\n"
            "[botyaradm] Если этого не произошло — нажми Ctrl+Alt+F2: там ждёт обычный вход."
        ),
        "greetd_exited_with_session": (
            "[botyaradm] Сессия запущена — экран входа передал управление и завершился."
        ),


        # Меню питания (menu.py)
        "power_reboot_title": "Перезагрузить",
        "power_reboot_desc": "Перезапуск системы",
        "power_poweroff_title": "Выключить компьютер",
        "power_poweroff_desc": "Полное завершение работы",
        "power_suspend_title": "Спящий режим",
        "power_suspend_desc": "Приостановка работы (Suspend)",
        "power_cancel_title": "Отмена",
        "power_cancel_desc": "Вернуться в главное меню",
        "power_heading": "Управление питанием:",
        "power_box_title": "Питание",
        "power_confirm": " [?] Подтвердить «{title}»?  [Enter / y] Да   [Esc / n] Нет",
        "power_hints": " [Up/Down,j/k] Выбор  [1-4] Быстро  [Enter] Выбрать  [Esc/q] Назад",

        # Меню настроек (settings_menu.py)
        "settings_banner": " [ botyaradm // Настройки ]",
        "settings_heading": "Настройки botyaradm",
        "settings_subtitle": "   Изменения сохраняются сразу · Esc — вернуться в меню",
        "settings_list_title": "Настройки",
        "settings_search_prompt": " [/] Поиск по настройкам (botyaramatch)",
        "settings_hints_search": " [Enter] Изменить  [Up/Down] Выбор  [Backspace] Стереть  [Esc] Отмена поиска",
        "settings_hints_search_short": " [Enter] Изменить  [Backspace] Стереть  [Esc] Отмена",
        "settings_hints_normal": " [Up/Down,j/k] Выбор [/] Поиск [Enter] Изм. [←/→] Перекл. [Esc] Назад",
        "settings_hints_normal_short": " [Up/Down] Выбор [/] Поиск [Enter] Изменить [Esc] Назад",

        # Строки настроек
        "opt_language": "Язык интерфейса",
        "opt_theme": "Тема оформления",
        "opt_theme_with_schedule": "{base} ({scheduled})",
        "opt_theme_schedule": "Темы по времени (расписание)",
        "opt_theme_schedule_on": "Вкл · {count} ч",
        "opt_hidden_themes": "Скрывать темы",
        "opt_time_format": "Формат времени",
        "opt_time_12h": "12ч (AM/PM)",
        "opt_time_24h": "24ч",
        "opt_show_seconds": "Показывать секунды в часах",
        "opt_show_borders": "Обводка (рамки) у всех меню",
        "opt_border_style": "Стиль рамок меню",
        "opt_pointer_style": "Указатель выбранного пункта",
        "opt_hidden_sessions": "Скрыть DE/WM",
        "opt_show_ascii_logo": "ASCII-логотип в шапке",
        "opt_ascii_logo_style": "Стиль ASCII-логотипа",
        "opt_ascii_custom_text": "Текст своего ASCII-арта",
        "opt_show_status_bar": "Строка статуса (часы, юзер)",
        "opt_show_greeting": "Приветствие в главном меню",
        "opt_show_session_type": "Теги [X11] / [Wayland] / [TTY]",
        "opt_show_last_marker": "Маркер {marker} у последней сессии",
        "opt_show_hints": "Подсказки клавиш внизу",
        "opt_auto_select_timeout": "Таймаут автозапуска",
        "opt_ask_user_always": "Всегда спрашивать пользователя",
        "opt_default_user": "Пользователь по умолчанию",
        "opt_require_password": "Запрашивать пароль при входе",
        "opt_require_password_hook_missing": "в greetd не работает: перезапустите greetd-install.sh",
        "opt_git_update": "Проверить обновления (git pull)",
        "opt_git_press_enter": "Нажми Enter",
        "opt_git_no_repo": "Нет .git",
        "opt_reset_defaults": "Сбросить настройки по умолчанию",

        # Подэкраны настроек
        "lang_step_label": "Язык",
        "lang_title": "Выбери язык интерфейса:",
        "lang_subtitle": "Изменения применятся сразу ко всем меню botyaradm",

        "pointer_step_label": "Указатель",
        "pointer_title": "Выбери указатель выбранного пункта:",
        "pointer_subtitle": "Будет использоваться во всех меню botyaradm",

        "border_step_label": "Рамки",
        "border_title": "Выбери стиль рамок меню:",
        "border_subtitle": "Стрелки — живой предпросмотр! Используется во всех меню",

        "theme_step_label": "Тема",
        "theme_title": "Выбери тему оформления:",
        "theme_sub_no_rand": "{count} {word} · стрелки — живой предпросмотр!",
        "theme_sub_with_rand": "Случайные темы + {count} {word} · стрелки — живой предпросмотр!",

        "default_user_step_label": "Пользователь",
        "default_user_title": "Пользователь по умолчанию:",
        "default_user_subtitle": "Этот пользователь будет входить автоматически",

        # Скрытие сессий
        "hs_banner": " [ botyaradm // Скрытие DE/WM ]",
        "hs_heading": "Отметь пункты, которые нужно скрыть из главного меню",
        "hs_subtitle": "   [x] Скрыто  [ ] Показано · Минимум 1 пункт должен остаться",
        "hs_list_title": "Сессии",
        "hs_empty": "   Нет обнаруженных DE/WM.",
        "hs_hints": " [Up/Down,j/k] Выбор  [Space/Enter] Скрыть/Показать  [Esc] Назад",
        "hs_warn_last": "Нельзя скрыть последний оставшийся пункт!",

        # Скрытие тем
        "ht_banner": " [ botyaradm // Скрывать темы ]",
        "ht_heading": "Отметь группы или темы, которые нужно скрыть",
        "ht_subtitle": "   [x] Скрыто  [-] Через фильтр  [ ] Видно · можно выбрать несколько",
        "ht_search_prompt": " [/] Поиск по фильтрам и темам (botyaramatch)",
        "ht_list_title": "Фильтры и темы ({counter})",
        "ht_hints_search": " [Enter] Перекл.  [Up/Down] Выбор  [Backspace] Стереть  [Esc] Отмена поиска",
        "ht_hints_search_short": " [Enter] Перекл.  [Backspace] Стереть  [Esc] Отмена",
        "ht_hints_normal": " [Up/Down] Выбор  [Space/Enter] Перекл.  [/] Поиск  [c] Сброс  [Esc] Назад",
        "ht_hints_normal_short": " [Space/Enter] Перекл.  [/] Поиск  [c] Сброс  [Esc] Назад",
        "ht_warn_all": "Нельзя скрыть все темы — должна остаться хотя бы одна!",

        # Git update
        "git_banner": " [ botyaradm // Обновление через git pull ]",
        "git_press_restart": " Нажми любую клавишу — botyaradm перезапустится...",
        "git_press_back": " Нажми любую клавишу для возврата в настройки...",
        "git_checking_title": "Проверка обновлений...",
        "git_checking_msg": "Проверяем подключение к интернету и выполняем git pull --ff-only...",
        "git_done_ok": "Обновление завершено",
        "git_done_err": "Не удалось обновиться",

        # ASCII экраны
        "ascii_style_title": "[ Стиль ASCII-логотипа ]",
        "ascii_preview_hdr": "Предпросмотр",
        "ascii_choose_style": "Выбери стиль",
        "ascii_style_hints": " [Up/Down,j/k] Выбор  [Enter] Применить  [Esc/q] Назад",
        "ascii_custom_short": "Текст ASCII: ",
        "ascii_custom_title": "[ Генератор ASCII-арта из текста ]",
        "ascii_custom_prompt": " Введи текст (до {max_len} символов, латиница/кириллица): ",
        "ascii_custom_hints": " [Enter] Сохранить и применить  [Backspace] Стереть  [Esc] Отмена",

        # Расписание тем
        "sched_banner": " [ botyaradm // Темы по времени ]",
        "sched_heading": "Переключение тем по времени",
        "sched_subtitle": "   Enter на часе — выбрать тему · назначено часов: {assigned}/24",
        "sched_list_title": "Часы",
        "sched_hints": " [Up/Down] Выбор  [Enter] Тема/Вкл  [Space] Вкл/Выкл  [Esc] Назад",
        "sched_toggle_label": "Использовать расписание тем",
        "sched_presets_label": "Готовые пресеты расписания",
        "sched_presets_value": "{count} пресетов",
        "sched_now_suffix": " · сейчас",
        "sched_clear_label": "Сбросить все часы",
        "sched_hour_step": "Час {hour}",
        "sched_hour_title": "Тема для {hour}:",
        "sched_hour_subtitle": "Случайные темы меняются каждый час · стрелки — живой предпросмотр",
        "sched_presets_step": "Пресеты",
        "sched_presets_title": "Выбери готовое расписание тем:",
        "sched_presets_subtitle": "Сразу включит расписание и заполнит часы по шаблону",

        # Setup Wizard (setup_wizard.py)
        "wiz_search_prompt": " [/] Поиск по темам (botyaramatch)",
        "wiz_theme_title": "Тема {cur}/{total}",
        "wiz_options_title": "Варианты",
        "wiz_preview_title": "Предпросмотр: {name}",
        "wiz_preview_timer": " [!] Автозапуск через 4 сек... [########..]",
        "wiz_hints_search": " [Enter] Выбрать  [Up/Down] Навигация  [Backspace] Стереть  [Esc] Отмена поиска",
        "wiz_hints_search_short": " [Enter] Выбрать  [Backspace] Стереть  [Esc] Отмена",
        "wiz_hint_back": "  [b] Назад",
        "wiz_hint_search": "  [/] Поиск",
        "wiz_hint_page": "  [PgUp/PgDn] Стр.",
        "wiz_hint_quick_full": "  [1-9] Быстро  [PgUp/PgDn]",
        "wiz_hint_quick_short": "  [1-9] Быстро",
        "wiz_hints_normal": " [Up/Down,j/k] Выбор{quick}{search}  [Enter] Далее{back}  [Esc] Выход",
        "wiz_hints_med": " [Up/Down] Выбор{quick}{search}  [Enter] Далее{back}  [Esc] Выход",
        "wiz_hints_compact": " [Up/Down] Выбор{search}  [Enter] Далее{back}  [Esc] Выход",
        "wiz_step_label": "Шаг {num}/{total}",
        "wiz_lang_title": "Выбери язык интерфейса / Choose interface language:",
        "wiz_lang_subtitle": "Язык всегда можно изменить позже в настройках [w]",
        "wiz_ask_user_title": "Всегда спрашивать, какого пользователя использовать?",
        "wiz_ask_user_sub": "Обнаружено пользователей в системе: {count} ({users})",
        "wiz_ask_user_yes": "Да, спрашивать при каждом запуске",
        "wiz_ask_user_yes_desc": "Меню выбора пользователя",
        "wiz_ask_user_no": "Нет, использовать одного по умолчанию",
        "wiz_ask_user_no_desc": "Быстрый вход без выбора",
        "wiz_def_user_title": "Какого пользователя использовать по умолчанию?",
        "wiz_def_user_sub": "Этот пользователь будет выбираться автоматически",
        "wiz_pwd_title": "Запрашивать пароль при входе?",
        "wiz_pwd_sub_single": "Найден 1 пользователь: {user} (выбран автоматически)",
        "wiz_pwd_sub_multi": "Проверка системного пароля через PAM / su при каждом входе",
        "wiz_pwd_no": "Нет, запускать без пароля",
        "wiz_pwd_no_desc": "Быстрый старт сессии",
        "wiz_pwd_yes": "Да, запрашивать системный пароль",
        "wiz_pwd_yes_desc": "Дополнительная защита TTY",

        # Темы (themes.py)
        "th_hide_light": "Скрывать светлые темы",
        "th_hide_light_desc": "Все {count} светлых тем",
        "th_hide_dark": "Скрывать тёмные темы",
        "th_hide_dark_desc": "Все {count} тёмных тем",
        "th_hide_random": "Скрывать случайные режимы",
        "th_hide_random_desc": "Убрать пункты «Случайная...» из выбора тем",
        "th_hide_family": "Скрывать семейство: {family}",
        "th_hide_family_desc": "Все {count} тем семейства {family}",
        "th_hide_family_light": "Скрывать светлые: {family}",
        "th_hide_family_light_desc": "Светлые темы семейства {family} ({count})",
        "th_hide_family_dark": "Скрывать тёмные: {family}",
        "th_hide_family_dark_desc": "Тёмные темы семейства {family} ({count})",
        "th_tone_light": "Светлая",
        "th_tone_dark": "Тёмная",
        "th_spec_unset": "Без изменений",
        "th_spec_unset_desc": "Оставить тему предыдущего часа",
        "th_spec_app": "Тема приложения",
        "th_spec_app_full": "Установленная тема в приложении",
        "th_spec_app_desc_named": "Основная тема ({name})",
        "th_spec_app_desc": "Использовать основную тему из настроек",
        "th_spec_random": "Случайная тема",
        "th_spec_random_desc": "Любая из {count} тем · каждый час новая",
        "th_spec_random_light": "Случайная (светлая)",
        "th_spec_random_light_opt": "Случайная (только светлые)",
        "th_spec_random_light_desc": "Из {count} светлых тем",
        "th_spec_random_dark": "Случайная (тёмная)",
        "th_spec_random_dark_opt": "Случайная (только тёмные)",
        "th_spec_random_dark_desc": "Из {count} тёмных тем",
        "th_spec_random_family": "Случайная: {family}",
        "th_spec_random_family_desc": "Любая из {count} тем семейства {family}",
        "th_spec_random_family_light": "Случайная светлая: {family}",
        "th_spec_random_family_light_desc": "Светлые темы семейства {family} ({count})",
        "th_spec_random_family_dark": "Случайная тёмная: {family}",
        "th_spec_random_family_dark_desc": "Тёмные темы семейства {family} ({count})",
        "preset_day_app_name": "День светлый · Ночь тема приложения",
        "preset_day_app_desc": "08:00 случайная светлая · 20:00 тема приложения",
        "preset_day_night_rand_name": "День / Ночь (случайные)",
        "preset_day_night_rand_desc": "08:00 случайная светлая · 20:00 случайная тёмная",
        "preset_catppuccin_name": "Catppuccin: День / Ночь",
        "preset_catppuccin_desc": "08:00 Catppuccin Latte · 20:00 Catppuccin Mocha",
        "preset_gruvbox_name": "Gruvbox: День / Ночь",
        "preset_gruvbox_desc": "08:00 Gruvbox Light · 20:00 Gruvbox Dark",
        "preset_ayu_name": "Ayu: Утро / Вечер / Ночь",
        "preset_ayu_desc": "07:00 Light · 17:00 Mirage · 21:00 Dark",
        "preset_hourly_name": "Случайная тема каждый час",
        "preset_hourly_desc": "Новая случайная тема каждые 60 минут",

        # main.py / launcher.py / updater.py
        "cli_gui_running": "[botyaradm] Графическая сессия уже запущена!",
        "cli_tty_only": "[botyaradm] botyaradm предназначен для запуска из TTY.",
        "cli_no_sessions": "[botyaradm] Не найдено ни одной DE/WM!",
        "cli_return_tty": "[botyaradm] Возвращаю управление в TTY.",
        "cli_restart_failed": "[botyaradm] Не удалось перезапуститься автоматически. Перезапусти botyaradm вручную для применения обновления.",
        "cli_error": "[botyaradm] Ошибка: {err}",
        "launch_xinitrc_err": "[botyaradm] Ошибка создания xinitrc: {err}",
        "launch_failed": "[botyaradm] Ошибка: не удалось запустить {name}",
        "launch_cmd": "[botyaradm] Команда: {cmd}",
        "power_unknown_action": "Неизвестное действие питания: {action}",
        "power_no_tool": "Не найдена системная утилита (systemctl / loginctl).",
        "power_exec_err": "Не удалось выполнить {cmd}: {err}",
        "power_exit_code": "код возврата {code}",
        "power_cmd_failed": "Ошибка ({cmd}): {detail}",
        "upd_not_git": "Папка запуска не является git-репозиторием (.git не найден).",
        "upd_no_git_cmd": "Команда git не установлена в системе.",
        "upd_no_net": "Нет подключения к интернету.",
        "upd_timeout": "Превышено время ожидания ответа от сервера (git pull).",
        "upd_run_err": "Не удалось запустить git: {err}",
        "upd_unknown_err": "неизвестная ошибка git pull",
        "upd_pull_err": "Ошибка git pull: {err}",
        "upd_up_to_date": "Уже установлена последняя версия botyaradm.",
        "upd_downloaded": "Обновления загружены.",
        "upd_system_setup_needed": (
            "⚠ Код обновлён, но системная часть — нет: чтобы «вход без пароля» в greetd "
            "заработал, один раз выполни от root: sudo ./greetd-install.sh"
        ),
        "upd_installed": "Обновление установлено ({summary}). botyaradm перезапустится автоматически для применения.",

        # greetd
        "greetd_no_socket": "[botyaradm] Переменная GREETD_SOCK не задана (или сокет недоступен). Флаг --greetd запускается только самим демоном greetd; для ручного запуска из TTY запускай просто: botyaradm",
        "greetd_auth_failed": "[botyaradm] Не удалось создать сессию greetd для {user}: {err}",
        "greetd_no_startx": "Не установлен startx (пакет xorg-xinit) — он необходим для запуска X11-сессий.",
        "greetd_start_failed": "Не удалось запустить сессию через greetd.",
        "greetd_launch_err_banner": " [!] Ошибка запуска: {err} (нажми любую клавишу)",
        "greetd_returned_from_session": (
            "[botyaradm] Возврат из сессии ({details}) — запускаю экран входа…"
        ),
        "greetd_hold_press_key": "[botyaradm] Нажми любую клавишу, чтобы попробовать снова… ",
        "greetd_wizard_cancelled": (
            "[botyaradm] Мастер настройки отменён — возвращаюсь к экрану входа."
        ),
        "greetd_auth_cancelled": "[botyaradm] Вход отменён — возвращаюсь к экрану входа.",
        "greetd_interrupted": (
            "[botyaradm] Экран входа остановлен (Ctrl+C). greetd перезапустит его сам —\n"
            "[botyaradm] экран входа не завершается, чтобы не оказаться в голом tty."
        ),
        "greetd_restart_help": (
            "\n[botyaradm] Экран входа завершился до создания сессии.\n"
            "[botyaradm] Если это случилось сразу после «Выхода» из DE/WM и ты остался в tty —\n"
            "[botyaradm] greetd не смог перезапустить команду из [default_session], а systemd\n"
            "[botyaradm] после 5 падений подряд оставил VT обычному getty (start-limit-hit).\n"
            "[botyaradm] Что проверить:\n"
            "[botyaradm]   journalctl -b -u greetd.service -n 50 --no-pager\n"
            "[botyaradm]   sudo systemctl status greetd.service\n"
            "[botyaradm] Быстрое лечение:\n"
            "[botyaradm]   sudo systemctl reset-failed greetd && sudo systemctl restart greetd\n"
            "[botyaradm] Полная профилактика от «проваливания в tty» ставится установщиком:\n"
            "[botyaradm]   sudo /opt/botyaradm/greetd-install.sh"
        ),

        # CLI --help
        "cli_unknown_options": "Неизвестный параметр: {options}\n\n",
        "cli_help": (
            "Использование: botyaradm [параметры]\n\n"
            "Режимы запуска (регистр опций не важен; короткие флаги можно комбинировать):\n"
            "  -m, --minimal         Минимальный цветной выбор DE/WM в терминале (без curses)\n"
            "  -s, --settings        Меню настроек (с -m — минималистичное цветное в терминале)\n"
            "  -c, --config          Выбрать редактор терминала и открыть settings.json\n"
            "  -g, --greetd          Режим greeter для демона greetd\n"
            "  -w, --setup, --wizard Мастер первоначальной настройки\n"
            "  -e, --launch SESSION  Сразу запустить указанную DE/WM (имя/команда/поиск)\n"
            "      --power ACTION    Питание: reboot, poweroff или suspend\n"
            "      --uninstall       Удалить botyaradm и восстановить дисплей-менеджер\n\n"
            "Переопределения для текущего запуска:\n"
            "  -t, --theme SPEC      Временная тема (ID, имя или random / random_dark и др.)\n"
            "  -l, --lang CODE       Язык интерфейса на этот запуск (ru | en)\n"
            "  -u, --user NAME       Выбрать пользователя\n"
            "  -n, --no-autostart    Отключить таймер автовыбора сессии\n"
            "      --timeout SEC     Таймаут автозапуска на этот запуск (0..300)\n"
            "      --password        Требовать пароль в этом запуске\n"
            "      --no-password     Не запрашивать пароль в этом запуске\n"
            "      --logo STYLE      Стиль ASCII-логотипа (classic, block, slant, cyber, cat...)\n"
            "      --no-logo         Скрыть ASCII-логотип\n"
            "      --pointer=SYM     Указатель выбранного пункта (>>, >, ->, ...)\n"
            "      --border-style S  Стиль рамок меню (classic, rounded, double, heavy...)\n"
            "      --no-borders      Отключить рамки меню\n"
            "      --no-hints        Скрыть подсказки клавиш внизу\n"
            "      --no-status-bar   Скрыть строку статуса\n"
            "      --no-greeting     Скрыть приветствие\n"
            "      --no-clear        Не очищать терминал при старте/выходе\n"
            "      --12h / --24h     Формат времени 12ч или 24ч\n"
            "      --color           Принудительно включить ANSI-цвета\n"
            "      --no-color        Отключить ANSI-цвета (--monochrome)\n"
            "  -d, --dry-run         Симуляция запуска/действий без выполнения\n\n"
            "Информация, списки и диагностика:\n"
            "      --status          Сводка состояния, активной темы и сессий\n"
            "      --doctor          Полная диагностика системы и окружения\n"
            "      --check           Проверка curses и интерактивного TTY\n"
            "      --list-sessions   Список обнаруженных DE/WM с типами и тегами\n"
            "      --list-themes     Список всех тем с цветовыми образцами\n"
            "      --list-users      Список обнаруженных пользователей системы\n"
            "      --list-ascii      Предпросмотр всех стилей ASCII-логотипа\n"
            "      --preview-logo [S] Вывести текущий (или указанный) ASCII-логотип\n"
            "      --history         История запусков DE/WM\n"
            "      --config-path     Пути к директории конфигурации и файлам\n"
            "      --show-config     Показать текущие настройки (settings.json)\n"
            "  -j, --json            Вывод в формате JSON для информационных команд\n\n"
            "Управление настройками и обслуживание:\n"
            "      --get KEY         Показать значение конкретной настройки\n"
            "      --set KEY=VALUE   Изменить и сохранить настройку (можно несколько раз)\n"
            "      --reset           Сбросить настройки к значениям по умолчанию\n"
            "      --clear-history   Очистить историю запусков (history.json)\n"
            "      --export-config F Экспортировать настройки в файл F (или - в stdout)\n"
            "      --import-config F Импортировать настройки из файла F (или - из stdin)\n"
            "      --update          Проверить и установить обновления через git pull\n"
            "  -y, --yes             Подтверждать запросы без интерактива\n"
            "  -h, --help            Показать эту справку\n"
            "  -v, --version         Показать версию\n\n"
            "Примеры:\n"
            "  botyaradm -m | botyaradm -m -s | botyaradm -ms -t tokyo_night\n"
            "  botyaradm --list-themes | botyaradm --set theme=nord language=ru\n"
            "  botyaradm --launch hyprland --dry-run | botyaradm --doctor"
        ),
    },
    "en": {
        # Common
        "term_too_small": "botyaradm: terminal is too small",
        "setup_term_too_small": "botyaradm Setup: terminal is too small",
        "yes": "Yes",
        "no": "No",
        "on": "On",
        "off": "Off",
        "sec_short": "{n} sec",
        "all_shown": "All shown",
        "hidden_n": "Hidden: {n}",
        "hidden_n_of_m": "Hidden: {n}/{m}",
        "hidden_n_plus_rand": "Hidden: {n} + rand.",
        "hidden_rand_only": "Random hidden",
        "status_hidden": "Hidden",
        "status_via_filter": "Via filter",
        "status_visible": "Visible",
        "empty_search": "   Nothing found — adjust query or press Esc",
        "found_count": " /{query}_   found: {count}",
        "system_user": "System user",

        # Main menu (menu.py)
        "menu_status_user": " [*] {time}  |  User: {user}  |  {count} {sessions_word}",
        "menu_choose_de": "Choose DE/WM",
        "menu_autostart_line": " [!] Auto-launching \"{name}\" in {secs} sec... {bar}",
        "menu_autostart_cancel_hint": "     Press any key to cancel",
        "menu_autostart_cancelled": " [i] Auto-launch cancelled. Select a session manually.",
        "menu_hints_full": " [Up/Down,j/k] Select [1-9] Launch [w] Settings [p] Power [q] TTY",
        "menu_hints_short": " [Up/Down] Select [1-9] [w] Config [p] Power [q] TTY",
        "menu_settings_label": "Settings",
        "menu_power_label": "Power",

        # User menu (menu.py)
        "user_menu_heading": "Choose user to log in:",
        "user_menu_list_title": "Users",
        "user_menu_hints": " [Up/Down,j/k] [1-9] Quick  [PgUp/PgDn] Page  [Enter] Next  [q] TTY",

        # Password prompt (menu.py)
        "pwd_short": "Password:",
        "pwd_heading": "Authenticate user: {user}",
        "pwd_box_title": "Enter password",
        "pwd_prompt": "  Password: ",
        "pwd_checking": " [*] Verifying password...",
        "pwd_hints": " [Enter] Login  [Backspace] Erase  [Esc] Back to TTY",
        "pwd_invalid": "Wrong password. Please try again.",
        "pwd_enter_tty": "Press Esc again to open a TTY…",
        "pwd_enter_tty_esc": " [Esc] Open TTY (tty{vt})",
        "pwd_greetd_hook_missing": (
            "greetd itself asks for the password, not botyaradm: the 'Ask for password' "
            "setting is off, but /etc/pam.d/greetd has no hook. Re-run greetd-install.sh."
        ),
        "pwd_hints_tty": " [Enter] Login  [Esc] Go to TTY (tty{vt})  [F2] Change password",

        # Login failure reasons (auth.py / greetd_ipc.py)
        "auth_state_password_expired": (
            "The password for {user} is CORRECT but EXPIRED.\n"
            "  While it stays expired PAM rejects every login at once: the display\n"
            "  manager, SSH (which cannot offer a password change without a TTY)\n"
            "  and the console. That is the classic \"correct password rejected\n"
            "  everywhere\" case.\n"
            "  Fix: press [F2] on the login screen to change it here, or as root:\n"
            "  chage -d $(date +%Y-%m-%d) {user}   (or passwd {user})."
        ),
        "auth_state_account_expired": (
            "The account of {user} has EXPIRED (account expiry, `chage -E`).\n"
            "  The password itself may still be correct.\n"
            "  Fix as root: chage -E -1 {user}   (clear the expiry date)"
        ),
        "auth_state_locked": (
            "The account of {user} is LOCKED. The password is correct, but login\n"
            "  is forbidden. As root: passwd -u {user} (remove the leading \"!\" in\n"
            "  /etc/shadow). Also check pam_faillock after repeated failures:\n"
            "  faillock --user {user} --reset"
        ),
        "auth_state_no_password": (
            "{user} has no password at all (empty field in /etc/shadow).\n"
            "  SSH and display managers refuse such logins. Set one: passwd {user}"
        ),
        "auth_state_unavailable": (
            "Could not verify the password of {user}: the PAM subsystem reports a\n"
            "  failure rather than a wrong password. Check /etc/pam.d/login and the\n"
            "  pam_unix lines in /etc/pam.d/."
        ),
        "greetd_auth_expired": (
            "The password is correct but expired — greetd/PAM requires a change.\n"
            "  Until it is changed no login works here or over SSH.\n"
            "  Press [F2] on the login screen, or as root: passwd <user>"
        ),
        "greetd_auth_locked": (
            "The account is locked. Unlock it as root:\n"
            "  passwd -u <user>   (and check faillock --user <user>)"
        ),
        "greetd_auth_stale": (
            "The greetd PAM session is no longer active (\"no session under\n"
            "  configuration\"); the message above belonged to the previous attempt.\n"
            "  The login screen will start over — the password is not the issue."
        ),

        # Password change (menu.py / password_change.py)
        "pwd_change_short": "Change password",
        "pwd_change_heading": "Change password: {user}",
        "pwd_change_box_title": "New password",
        "pwd_change_old_label": "Current password",
        "pwd_change_new_label": "New password",
        "pwd_change_again_label": "Repeat new",
        "pwd_change_rules_hint": " Password policy is enforced by PAM (pam_pwquality/cracklib)",
        "pwd_change_hints": " [Tab] Field  [Enter] Next/Change  [Esc] Back",
        "pwd_change_checking": " [*] Changing password...",
        "pwd_change_empty": "The password cannot be empty.",
        "pwd_change_same": "The new password matches the current one.",
        "pwd_change_mismatch": "Passwords do not match. Enter the new one again.",
        "pwd_change_weak": "PAM rejected the password: it is too weak or fails the quality check.",
        "pwd_change_wrong_old": "The current password is incorrect.",
        "pwd_change_not_expired": "The password is not expired, so this screen will not change it.",
        "pwd_change_denied_other_user": (
            "Only root can change another user's password — in greetd, greetd does it"
        ),
        "pwd_change_failed": "Could not change the password: {err}",
        "pwd_change_no_tool": "The passwd utility is missing and libpam is unavailable.",
        "pwd_change_done": "Password changed. Log in with the new password.",

        # Leaving to a TTY (vt_utils.py / tty_session.py)
        "tty_session_name": "TTY (login shell)",
        "tty_switch_blocked": (
            "Could not switch the console to tty{vt}: the VT is grabbed by a\n"
            "  graphical session or the process lacks permission. Press Ctrl+Alt+F2\n"
            "  (or F3…F6) to reach a text console manually; Ctrl+Alt+F1 returns."
        ),
        "tty_no_console": (
            "No real console is available: this system has no virtual terminals\n"
            "  (container / serial console). Use Ctrl+Alt+F2…F6 or connect over SSH."
        ),
        "tty_manual_hint": (
            "[botyaradm] To reach a real TTY press Ctrl+Alt+F2 (F3…F6).\n"
            "[botyaradm] Ctrl+Alt+F1 returns to the login screen."
        ),
        "tty_exec_failed": "Could not start the shell {shell}: {err}",
        "greetd_tty_switch_failed": "[botyaradm] Could not switch to a TTY: {err}",
        "greetd_esc_hint": (
            "[botyaradm] Esc on the login screen opens a real TTY (tty{vt}).\n"
            "[botyaradm] If nothing happened, press Ctrl+Alt+F2 for a regular login."
        ),
        "greetd_exited_with_session": (
            "[botyaradm] The session has started — the login screen handed over and exited."
        ),


        # Power menu (menu.py)
        "power_reboot_title": "Reboot",
        "power_reboot_desc": "Restart the system",
        "power_poweroff_title": "Power off",
        "power_poweroff_desc": "Shut down the computer",
        "power_suspend_title": "Suspend",
        "power_suspend_desc": "Put the system to sleep",
        "power_cancel_title": "Cancel",
        "power_cancel_desc": "Return to main menu",
        "power_heading": "Power management:",
        "power_box_title": "Power",
        "power_confirm": " [?] Confirm \"{title}\"?  [Enter / y] Yes   [Esc / n] No",
        "power_hints": " [Up/Down,j/k] Select  [1-4] Quick  [Enter] Choose  [Esc/q] Back",

        # Settings menu (settings_menu.py)
        "settings_banner": " [ botyaradm // Settings ]",
        "settings_heading": "botyaradm Settings",
        "settings_subtitle": "   Changes save instantly · Esc — return to menu",
        "settings_list_title": "Settings",
        "settings_search_prompt": " [/] Search settings (botyaramatch)",
        "settings_hints_search": " [Enter] Change  [Up/Down] Select  [Backspace] Erase  [Esc] Cancel search",
        "settings_hints_search_short": " [Enter] Change  [Backspace] Erase  [Esc] Cancel",
        "settings_hints_normal": " [Up/Down,j/k] Select [/] Search [Enter] Edit [←/→] Toggle [Esc] Back",
        "settings_hints_normal_short": " [Up/Down] Select [/] Search [Enter] Edit [Esc] Back",

        # Settings rows
        "opt_language": "Interface language",
        "opt_theme": "Color theme",
        "opt_theme_with_schedule": "{base} ({scheduled})",
        "opt_theme_schedule": "Time-of-day themes (schedule)",
        "opt_theme_schedule_on": "On · {count}h",
        "opt_hidden_themes": "Hide themes",
        "opt_time_format": "Time format",
        "opt_time_12h": "12h (AM/PM)",
        "opt_time_24h": "24h",
        "opt_show_seconds": "Show seconds in clock",
        "opt_show_borders": "Show borders in all menus",
        "opt_border_style": "Menu border style",
        "opt_pointer_style": "Selection pointer style",
        "opt_hidden_sessions": "Hide DE/WM",
        "opt_show_ascii_logo": "ASCII logo in header",
        "opt_ascii_logo_style": "ASCII logo style",
        "opt_ascii_custom_text": "Custom ASCII text",
        "opt_show_status_bar": "Status bar (clock, user)",
        "opt_show_greeting": "Greeting in main menu",
        "opt_show_session_type": "[X11] / [Wayland] / [TTY] tags",
        "opt_show_last_marker": "{marker} marker on last session",
        "opt_show_hints": "Keybind hints at bottom",
        "opt_auto_select_timeout": "Auto-launch timeout",
        "opt_ask_user_always": "Always ask for user",
        "opt_default_user": "Default user",
        "opt_require_password": "Require password on login",
        "opt_require_password_hook_missing": "not effective in greetd: re-run greetd-install.sh",
        "opt_git_update": "Check for updates (git pull)",
        "opt_git_press_enter": "Press Enter",
        "opt_git_no_repo": "No .git",
        "opt_reset_defaults": "Reset settings to defaults",

        # Settings sub-prompts
        "lang_step_label": "Language",
        "lang_title": "Choose interface language:",
        "lang_subtitle": "Applies immediately across all botyaradm menus",

        "pointer_step_label": "Pointer",
        "pointer_title": "Choose selection pointer style:",
        "pointer_subtitle": "Used across all botyaradm menus",

        "border_step_label": "Borders",
        "border_title": "Choose menu border style:",
        "border_subtitle": "Arrows — live preview! Used across all botyaradm menus",

        "theme_step_label": "Theme",
        "theme_title": "Choose a color theme:",
        "theme_sub_no_rand": "{count} {word} · arrows — live preview!",
        "theme_sub_with_rand": "Random themes + {count} {word} · arrows — live preview!",

        "default_user_step_label": "User",
        "default_user_title": "Default user:",
        "default_user_subtitle": "This user will be logged in automatically",

        # Hide sessions
        "hs_banner": " [ botyaradm // Hide DE/WM ]",
        "hs_heading": "Select items to hide from the main menu",
        "hs_subtitle": "   [x] Hidden  [ ] Shown · At least 1 item must remain",
        "hs_list_title": "Sessions",
        "hs_empty": "   No DE/WM sessions detected.",
        "hs_hints": " [Up/Down,j/k] Select  [Space/Enter] Toggle  [Esc] Back",
        "hs_warn_last": "Cannot hide the last remaining item!",

        # Hide themes
        "ht_banner": " [ botyaradm // Hide Themes ]",
        "ht_heading": "Select theme groups or individual themes to hide",
        "ht_subtitle": "   [x] Hidden  [-] Via filter  [ ] Visible · multi-select",
        "ht_search_prompt": " [/] Search filters and themes (botyaramatch)",
        "ht_list_title": "Filters & themes ({counter})",
        "ht_hints_search": " [Enter] Toggle  [Up/Down] Select  [Backspace] Erase  [Esc] Cancel search",
        "ht_hints_search_short": " [Enter] Toggle  [Backspace] Erase  [Esc] Cancel",
        "ht_hints_normal": " [Up/Down] Select  [Space/Enter] Toggle  [/] Search  [c] Clear  [Esc] Back",
        "ht_hints_normal_short": " [Space/Enter] Toggle  [/] Search  [c] Clear  [Esc] Back",
        "ht_warn_all": "Cannot hide all themes — at least one must remain visible!",

        # Git update
        "git_banner": " [ botyaradm // Update via git pull ]",
        "git_press_restart": " Press any key — botyaradm will restart...",
        "git_press_back": " Press any key to return to settings...",
        "git_checking_title": "Checking for updates...",
        "git_checking_msg": "Checking internet connection and running git pull --ff-only...",
        "git_done_ok": "Update complete",
        "git_done_err": "Update failed",

        # ASCII screens
        "ascii_style_title": "[ ASCII Logo Style ]",
        "ascii_preview_hdr": "Preview",
        "ascii_choose_style": "Choose style",
        "ascii_style_hints": " [Up/Down,j/k] Select  [Enter] Apply  [Esc/q] Back",
        "ascii_custom_short": "ASCII text: ",
        "ascii_custom_title": "[ Custom ASCII Art Generator ]",
        "ascii_custom_prompt": " Enter text (up to {max_len} chars, Latin/Cyrillic): ",
        "ascii_custom_hints": " [Enter] Save & apply  [Backspace] Erase  [Esc] Cancel",

        # Theme schedule
        "sched_banner": " [ botyaradm // Theme Schedule ]",
        "sched_heading": "Time-of-day theme switching",
        "sched_subtitle": "   Enter on an hour to pick a theme · assigned hours: {assigned}/24",
        "sched_list_title": "Hours",
        "sched_hints": " [Up/Down] Select  [Enter] Pick/Toggle  [Space] On/Off  [Esc] Back",
        "sched_toggle_label": "Enable theme schedule",
        "sched_presets_label": "Schedule presets",
        "sched_presets_value": "{count} presets",
        "sched_now_suffix": " · now",
        "sched_clear_label": "Clear all hours",
        "sched_hour_step": "Hour {hour}",
        "sched_hour_title": "Theme for {hour}:",
        "sched_hour_subtitle": "Random themes change every hour · arrows — live preview",
        "sched_presets_step": "Presets",
        "sched_presets_title": "Choose a schedule preset:",
        "sched_presets_subtitle": "Immediately enables schedule and populates hours",

        # Setup Wizard (setup_wizard.py)
        "wiz_search_prompt": " [/] Search themes (botyaramatch)",
        "wiz_theme_title": "Theme {cur}/{total}",
        "wiz_options_title": "Options",
        "wiz_preview_title": "Preview: {name}",
        "wiz_preview_timer": " [!] Auto-launch in 4 sec... [########..]",
        "wiz_hints_search": " [Enter] Select  [Up/Down] Navigate  [Backspace] Erase  [Esc] Cancel search",
        "wiz_hints_search_short": " [Enter] Select  [Backspace] Erase  [Esc] Cancel",
        "wiz_hint_back": "  [b] Back",
        "wiz_hint_search": "  [/] Search",
        "wiz_hint_page": "  [PgUp/PgDn] Page",
        "wiz_hint_quick_full": "  [1-9] Quick  [PgUp/PgDn]",
        "wiz_hint_quick_short": "  [1-9] Quick",
        "wiz_hints_normal": " [Up/Down,j/k] Select{quick}{search}  [Enter] Next{back}  [Esc] Exit",
        "wiz_hints_med": " [Up/Down] Select{quick}{search}  [Enter] Next{back}  [Esc] Exit",
        "wiz_hints_compact": " [Up/Down] Select{search}  [Enter] Next{back}  [Esc] Exit",
        "wiz_step_label": "Step {num}/{total}",
        "wiz_lang_title": "Choose interface language / Выбери язык интерфейса:",
        "wiz_lang_subtitle": "You can change the language anytime later in Settings [w]",
        "wiz_ask_user_title": "Always ask which user to log in as?",
        "wiz_ask_user_sub": "Detected system users: {count} ({users})",
        "wiz_ask_user_yes": "Yes, ask on every startup",
        "wiz_ask_user_yes_desc": "Show user picker menu",
        "wiz_ask_user_no": "No, use a single default user",
        "wiz_ask_user_no_desc": "Fast login without picking",
        "wiz_def_user_title": "Which user should be used by default?",
        "wiz_def_user_sub": "This user will be selected automatically",
        "wiz_pwd_title": "Require password on login?",
        "wiz_pwd_sub_single": "1 user found: {user} (selected automatically)",
        "wiz_pwd_sub_multi": "Verify system password via PAM / su on every login",
        "wiz_pwd_no": "No, launch without password",
        "wiz_pwd_no_desc": "Fast session startup",
        "wiz_pwd_yes": "Yes, require system password",
        "wiz_pwd_yes_desc": "Extra TTY security",

        # Themes (themes.py)
        "th_hide_light": "Hide light themes",
        "th_hide_light_desc": "All {count} light themes",
        "th_hide_dark": "Hide dark themes",
        "th_hide_dark_desc": "All {count} dark themes",
        "th_hide_random": "Hide random modes",
        "th_hide_random_desc": "Remove 'Random...' options from theme pickers",
        "th_hide_family": "Hide family: {family}",
        "th_hide_family_desc": "All {count} themes in {family} family",
        "th_hide_family_light": "Hide light: {family}",
        "th_hide_family_light_desc": "Light themes in {family} family ({count})",
        "th_hide_family_dark": "Hide dark: {family}",
        "th_hide_family_dark_desc": "Dark themes in {family} family ({count})",
        "th_tone_light": "Light",
        "th_tone_dark": "Dark",
        "th_spec_unset": "No change",
        "th_spec_unset_desc": "Keep the previous hour's theme",
        "th_spec_app": "App theme",
        "th_spec_app_full": "App's configured theme",
        "th_spec_app_desc_named": "Base theme ({name})",
        "th_spec_app_desc": "Use the base theme from settings",
        "th_spec_random": "Random theme",
        "th_spec_random_desc": "Any of {count} themes · new every hour",
        "th_spec_random_light": "Random (light)",
        "th_spec_random_light_opt": "Random (light only)",
        "th_spec_random_light_desc": "From {count} light themes",
        "th_spec_random_dark": "Random (dark)",
        "th_spec_random_dark_opt": "Random (dark only)",
        "th_spec_random_dark_desc": "From {count} dark themes",
        "th_spec_random_family": "Random: {family}",
        "th_spec_random_family_desc": "Any of {count} themes in {family} family",
        "th_spec_random_family_light": "Random light: {family}",
        "th_spec_random_family_light_desc": "Light themes in {family} family ({count})",
        "th_spec_random_family_dark": "Random dark: {family}",
        "th_spec_random_family_dark_desc": "Dark themes in {family} family ({count})",
        "preset_day_app_name": "Light Day · App Theme Night",
        "preset_day_app_desc": "08:00 random light · 20:00 app theme",
        "preset_day_night_rand_name": "Day / Night (random)",
        "preset_day_night_rand_desc": "08:00 random light · 20:00 random dark",
        "preset_catppuccin_name": "Catppuccin: Day / Night",
        "preset_catppuccin_desc": "08:00 Catppuccin Latte · 20:00 Catppuccin Mocha",
        "preset_gruvbox_name": "Gruvbox: Day / Night",
        "preset_gruvbox_desc": "08:00 Gruvbox Light · 20:00 Gruvbox Dark",
        "preset_ayu_name": "Ayu: Morning / Evening / Night",
        "preset_ayu_desc": "07:00 Light · 17:00 Mirage · 21:00 Dark",
        "preset_hourly_name": "Random theme every hour",
        "preset_hourly_desc": "A new random theme every 60 minutes",

        # main.py / launcher.py / updater.py
        "cli_gui_running": "[botyaradm] A graphical session is already running!",
        "cli_tty_only": "[botyaradm] botyaradm is meant to be launched from a TTY.",
        "cli_no_sessions": "[botyaradm] No DE/WM sessions found!",
        "cli_return_tty": "[botyaradm] Returning control to TTY.",
        "cli_restart_failed": "[botyaradm] Failed to restart automatically. Restart botyaradm manually to apply the update.",
        "cli_error": "[botyaradm] Error: {err}",
        "launch_xinitrc_err": "[botyaradm] Failed to create xinitrc: {err}",
        "launch_failed": "[botyaradm] Error: failed to launch {name}",
        "launch_cmd": "[botyaradm] Command: {cmd}",
        "power_unknown_action": "Unknown power action: {action}",
        "power_no_tool": "No system power utility found (systemctl / loginctl).",
        "power_exec_err": "Failed to run {cmd}: {err}",
        "power_exit_code": "exit code {code}",
        "power_cmd_failed": "Error ({cmd}): {detail}",
        "upd_not_git": "App directory is not a git repository (.git not found).",
        "upd_no_git_cmd": "git command is not installed on this system.",
        "upd_no_net": "No internet connection.",
        "upd_timeout": "Timed out waiting for server response (git pull).",
        "upd_run_err": "Failed to run git: {err}",
        "upd_unknown_err": "unknown git pull error",
        "upd_pull_err": "git pull error: {err}",
        "upd_up_to_date": "botyaradm is already up to date.",
        "upd_downloaded": "Updates downloaded.",
        "upd_system_setup_needed": (
            "⚠ Code updated, but the system part was not: to make passwordless login "
            "work in greetd, run once as root: sudo ./greetd-install.sh"
        ),
        "upd_installed": "Update installed ({summary}). botyaradm will restart automatically to apply it.",

        # greetd
        "greetd_no_socket": "[botyaradm] GREETD_SOCK is not set (or socket does not exist). --greetd is only used by the greetd daemon itself; to launch manually from a TTY, simply run: botyaradm",
        "greetd_auth_failed": "[botyaradm] Failed to create greetd session for {user}: {err}",
        "greetd_no_startx": "startx (xorg-xinit) is not installed — required to start X11 sessions.",
        "greetd_start_failed": "Failed to start session via greetd.",
        "greetd_launch_err_banner": " [!] Launch error: {err} (press any key)",
        "greetd_returned_from_session": (
            "[botyaradm] Returned from session ({details}) — starting the login screen…"
        ),
        "greetd_hold_press_key": "[botyaradm] Press any key to try again… ",
        "greetd_wizard_cancelled": (
            "[botyaradm] Setup wizard cancelled — returning to the login screen."
        ),
        "greetd_auth_cancelled": "[botyaradm] Login cancelled — returning to the login screen.",
        "greetd_interrupted": (
            "[botyaradm] The login screen was interrupted (Ctrl+C). greetd will restart it —\n"
            "[botyaradm] the screen is kept alive so you are not dropped to a bare tty."
        ),
        "greetd_restart_help": (
            "\n[botyaradm] The login screen exited before creating a session.\n"
            "[botyaradm] If this happened right after logging out of your DE/WM and you were\n"
            "[botyaradm] dropped to a bare tty, greetd failed to restart [default_session] and\n"
            "[botyaradm] systemd gave up after 5 crashes (start-limit-hit), handing the VT to getty.\n"
            "[botyaradm] What to check:\n"
            "[botyaradm]   journalctl -b -u greetd.service -n 50 --no-pager\n"
            "[botyaradm]   sudo systemctl status greetd.service\n"
            "[botyaradm] Quick fix:\n"
            "[botyaradm]   sudo systemctl reset-failed greetd && sudo systemctl restart greetd\n"
            "[botyaradm] For a permanent fix (no more drops to a bare tty), re-run the installer:\n"
            "[botyaradm]   sudo /opt/botyaradm/greetd-install.sh"
        ),

        # CLI --help
        "cli_unknown_options": "Unknown option(s): {options}\n\n",
        "cli_help": (
            "Usage: botyaradm [options]\n\n"
            "Modes (option-name case is ignored; short flags can be combined):\n"
            "  -m, --minimal         Colored minimal inline DE/WM selector (no curses)\n"
            "  -s, --settings        Open settings menu (with -m: colored minimal inline menu)\n"
            "  -c, --config          Pick a terminal editor and open settings.json\n"
            "  -g, --greetd          Run as a greetd greeter (daemon only)\n"
            "  -w, --setup, --wizard Force-open the initial Setup Wizard\n"
            "  -e, --launch SESSION  Directly launch a DE/WM (by name, command, or search)\n"
            "      --power ACTION    Execute power action: reboot, poweroff, or suspend\n"
            "      --uninstall       Uninstall botyaradm and restore the display manager\n\n"
            "Per-run overrides:\n"
            "  -t, --theme SPEC      Override color theme (ID, name, random, random_dark...)\n"
            "  -l, --lang CODE       Override interface language for this run (ru | en)\n"
            "  -u, --user NAME       Select a user\n"
            "  -n, --no-autostart    Disable the auto-launch countdown\n"
            "      --timeout SEC     Override auto-launch timeout (0..300)\n"
            "      --password        Require a password for this run\n"
            "      --no-password     Skip the password prompt for this run\n"
            "      --logo STYLE      Override ASCII logo style (classic, block, slant, cyber...)\n"
            "      --no-logo         Hide the ASCII logo\n"
            "      --pointer=SYM     Override selection pointer (>>, >, ->, ...)\n"
            "      --border-style S  Override menu border style (classic, rounded, double...)\n"
            "      --no-borders      Disable menu borders\n"
            "      --no-hints        Hide bottom keybind hints\n"
            "      --no-status-bar   Hide the status bar\n"
            "      --no-greeting     Hide the greeting line\n"
            "      --no-clear        Do not clear the terminal on startup/exit\n"
            "      --12h / --24h     Use 12-hour or 24-hour clock format\n"
            "      --color           Force ANSI colors in terminal output\n"
            "      --no-color        Disable ANSI colors (--monochrome)\n"
            "  -d, --dry-run         Simulate session/power/config actions without executing\n\n"
            "Info, listing & diagnostics:\n"
            "      --status          Show active theme, user, session, and greetd summary\n"
            "      --doctor          Run full system and environment diagnostics\n"
            "      --check           Check curses and interactive TTY availability\n"
            "      --list-sessions   List detected DE/WM sessions with types and tags\n"
            "      --list-themes     List all themes with live color swatches\n"
            "      --list-users      List detected system users\n"
            "      --list-ascii      Preview all ASCII logo styles\n"
            "      --preview-logo [S] Print current (or specified) ASCII logo in color\n"
            "      --history         Show DE/WM launch history\n"
            "      --config-path     Print config directory and file paths\n"
            "      --show-config     Print current settings (settings.json)\n"
            "  -j, --json            Output machine-readable JSON for info commands\n\n"
            "Configuration & maintenance:\n"
            "      --get KEY         Get a single setting value\n"
            "      --set KEY=VALUE   Update and save setting(s) (repeatable)\n"
            "      --reset           Reset settings.json to defaults\n"
            "      --clear-history   Clear launch history (history.json)\n"
            "      --export-config F Export settings to file F (or - for stdout)\n"
            "      --import-config F Import settings from file F (or - for stdin)\n"
            "      --update          Check for and install updates via git pull\n"
            "  -y, --yes             Auto-confirm CLI prompts\n"
            "  -h, --help            Show this help\n"
            "  -v, --version         Show version\n\n"
            "Examples:\n"
            "  botyaradm -m | botyaradm -m -s | botyaradm -ms -t tokyo_night\n"
            "  botyaradm --list-themes | botyaradm --set theme=nord language=en\n"
            "  botyaradm --launch hyprland --dry-run | botyaradm --doctor"
        ),
    },
}


def tr(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """Возвращает переведённую строку по ключу для текущего (или заданного) языка."""
    active = _resolve_lang(lang)
    table = _TRANSLATIONS.get(active, _TRANSLATIONS[DEFAULT_LANGUAGE])
    text = table.get(key)
    if text is None:
        text = _TRANSLATIONS[DEFAULT_LANGUAGE].get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError):
            return text
    return text
