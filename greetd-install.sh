#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# greetd-install.sh — Автоматическая установка и настройка botyaradm + greetd.
#
# Что делает скрипт:
#   1. Проверяет Python 3.10+ и модуль curses
#   2. Проверяет наличие greetd (если не установлен — предлагает установить
#      пакет под ваш дистрибутив: Arch, Debian/Ubuntu, Fedora, openSUSE,
#      Void, Alpine, Gentoo, Alt Linux)
#   3. Находит активные дисплей-менеджеры (sddm, gdm, lightdm, ly, lxdm и др.),
#      сохраняет прежний DM для будущего --uninstall и аккуратно отключает их
#      (без завершения текущей графической сессии!)
#   4. Устанавливает botyaradm в /opt/botyaradm и создаёт команду `botyaradm`
#   5. Определяет системного пользователя greetd (greeter / _greetd), создаёт
#      /var/lib/botyaradm и переносит существующие настройки (если есть)
#   6. Делает бэкап /etc/greetd/config.toml и прописывает запуск botyaradm
#   7. Добавляет правило Polkit для работы меню питания [p] на экране входа
#   7a. Включает «вход без пароля» в greetd: строка pam_exec.so в /etc/pam.d/greetd
#       + группа botyaradm-nopasswd (чтобы настройка require_password работала)
#   8. Включает автозапуск сервиса greetd при загрузке системы
#
# Удаление в любой момент:
#   botyaradm --uninstall
#   или: sudo ./greetd-install.sh --uninstall
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

REPO_URL="https://github.com/dimasbotyara/botyaradm.git"
INSTALL_DIR="/opt/botyaradm"
STATE_DIR="/var/lib/botyaradm"
GREETD_CONFIG="/etc/greetd/config.toml"
GREETD_BACKUP="/etc/greetd/config.toml.bak.botyaradm"
#: PAM-сервис, через который greetd проверяет пароль пользователя.
GREETD_PAM_SERVICE="greetd"
POLKIT_RULE="/etc/polkit-1/rules.d/50-botyaradm-greetd.rules"
CLI_WRAPPER="/usr/local/bin/botyaradm"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ASSUME_YES=false
NO_AUTOSTART=false
VT_NUM="1"
DO_UNINSTALL=false
SHOW_HELP=false
UI_LANG=""

# ─── Определение языка вывода ────────────────────────────────────────────────
detect_lang() {
    if [ -n "$UI_LANG" ]; then
        return
    fi
    local env_lang="${LC_ALL:-${LANG:-ru}}"
    case "${env_lang,,}" in
        en*) UI_LANG="en" ;;
        *)   UI_LANG="ru" ;;
    esac
}

# ─── Разбор аргументов ───────────────────────────────────────────────────────
ORIG_ARGS=("$@")
while [ $# -gt 0 ]; do
    case "$1" in
        -y|--yes)
            ASSUME_YES=true
            shift
            ;;
        --no-autostart)
            NO_AUTOSTART=true
            shift
            ;;
        --vt)
            VT_NUM="${2:-1}"
            shift 2
            ;;
        --vt=*)
            VT_NUM="${1#*=}"
            shift
            ;;
        --lang)
            UI_LANG="${2:-ru}"
            shift 2
            ;;
        --lang=*)
            UI_LANG="${1#*=}"
            shift
            ;;
        --uninstall)
            DO_UNINSTALL=true
            shift
            ;;
        -h|--help)
            SHOW_HELP=true
            shift
            ;;
        *)
            echo "[!] Unknown option / Неизвестный параметр: $1" >&2
            exit 1
            ;;
    esac
done

detect_lang

if [ "$SHOW_HELP" = true ]; then
    if [ "$UI_LANG" = "en" ]; then
        cat <<'EOF'
Usage: ./greetd-install.sh [options]

Options:
  -y, --yes         Automatic non-interactive confirmation
  --no-autostart    Disable auto-launch countdown timer on initial boot as well
  --vt <N>          Virtual terminal (TTY) number for greetd (default: 1)
  --lang <ru|en>    Installer interface language
  --uninstall       Run botyaradm uninstaller (--uninstall)
  -h, --help        Show this help message
EOF
    else
        cat <<'EOF'
Использование: ./greetd-install.sh [параметры]

Параметры:
  -y, --yes         Автоматическое подтверждение всех вопросов
  --no-autostart    Отключить таймер автовыбора сессии даже при первом старте ПК
  --vt <N>          Номер виртуального терминала (TTY) для greetd (по умолчанию: 1)
  --lang <ru|en>    Язык сообщений установщика (ru или en)
  --uninstall       Запустить полное удаление botyaradm (--uninstall)
  -h, --help        Показать эту справку
EOF
    fi
    exit 0
fi

# ─── Цвета оформления ────────────────────────────────────────────────────────
if [ -t 1 ]; then
    C_RESET=$'\033[0m'
    C_BOLD=$'\033[1m'
    C_CYAN=$'\033[36m'
    C_GREEN=$'\033[32m'
    C_YELLOW=$'\033[33m'
    C_RED=$'\033[31m'
else
    C_RESET="" C_BOLD="" C_CYAN="" C_GREEN="" C_YELLOW="" C_RED=""
fi

info()  { echo "${C_CYAN}[*]${C_RESET} $*"; }
ok()    { echo "${C_GREEN}[✓]${C_RESET} $*"; }
warn()  { echo "${C_YELLOW}[!]${C_RESET} $*"; }
err()   { echo "${C_RED}[✗]${C_RESET} $*" >&2; }

msg() {
    local ru="$1"
    local en="$2"
    if [ "$UI_LANG" = "en" ]; then
        printf '%s' "$en"
    else
        printf '%s' "$ru"
    fi
}

ask_yes_no() {
    local prompt_ru="$1"
    local prompt_en="$2"
    local default_yes="${3:-true}"

    if [ "$ASSUME_YES" = true ]; then
        return 0
    fi

    local suffix="[Y/n]"
    [ "$default_yes" = false ] && suffix="[y/N]"

    local prompt_text
    prompt_text="$(msg "$prompt_ru" "$prompt_en") ${suffix}: "
    local ans=""
    read -r -p "$prompt_text" ans || true
    ans="${ans,,}"

    if [ -z "$ans" ]; then
        [ "$default_yes" = true ] && return 0 || return 1
    fi
    case "$ans" in
        y|yes|д|да) return 0 ;;
        *) return 1 ;;
    esac
}

# ─── Режим удаления (--uninstall) ────────────────────────────────────────────
if [ "$DO_UNINSTALL" = true ]; then
    if [ -f "$INSTALL_DIR/main.py" ]; then
        exec python3 "$INSTALL_DIR/main.py" "${ORIG_ARGS[@]}"
    elif [ -f "$SCRIPT_DIR/main.py" ]; then
        exec python3 "$SCRIPT_DIR/main.py" "${ORIG_ARGS[@]}"
    else
        err "$(msg "main.py не найден ни в /opt/botyaradm, ни рядом со скриптом." \
                   "main.py was not found in /opt/botyaradm or next to this script.")"
        exit 1
    fi
fi

# ─── Повышение привилегий до root при необходимости ──────────────────────────
if [ "$(id -u)" -ne 0 ]; then
    info "$(msg "Для настройки greetd и установки в /opt/botyaradm нужны права root..." \
                "Root privileges are required to configure greetd and install to /opt/botyaradm...")"
    if command -v sudo >/dev/null 2>&1; then
        exec sudo -E bash "$0" "${ORIG_ARGS[@]}"
    elif command -v doas >/dev/null 2>&1; then
        exec doas bash "$0" "${ORIG_ARGS[@]}"
    else
        err "$(msg "Не найден sudo или doas. Запусти скрипт от имени root." \
                   "Neither sudo nor doas found. Please run this script as root.")"
        exit 1
    fi
fi

echo ""
if [ "$UI_LANG" = "en" ]; then
    echo "${C_BOLD}${C_CYAN}╔══════════════════════════════════════════════════════════════╗${C_RESET}"
    echo "${C_BOLD}${C_CYAN}║          botyaradm + greetd Installer & Configurator         ║${C_RESET}"
    echo "${C_BOLD}${C_CYAN}╚══════════════════════════════════════════════════════════════╝${C_RESET}"
else
    echo "${C_BOLD}${C_CYAN}╔══════════════════════════════════════════════════════════════╗${C_RESET}"
    echo "${C_BOLD}${C_CYAN}║         Установка и настройка botyaradm через greetd         ║${C_RESET}"
    echo "${C_BOLD}${C_CYAN}╚══════════════════════════════════════════════════════════════╝${C_RESET}"
fi
echo ""

# Валидация номера VT
if ! [[ "$VT_NUM" =~ ^[0-9]+$ ]] || [ "$VT_NUM" -lt 1 ] || [ "$VT_NUM" -gt 12 ]; then
    err "$(msg "Некорректный номер VT: $VT_NUM (ожидается число 1..12)." \
               "Invalid VT number: $VT_NUM (expected 1..12).")"
    exit 1
fi

# ─── Шаг 1: Проверка Python 3.10+ и curses ──────────────────────────────────
if ! command -v python3 >/dev/null 2>&1; then
    err "$(msg "Системный python3 не найден! Установи пакет python3 и повтори запуск." \
               "System python3 was not found! Install python3 and re-run.")"
    exit 1
fi

PYTHON_BIN="$(command -v python3)"
if ! "$PYTHON_BIN" -c 'import sys, curses; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    err "$(msg "Требуется Python 3.10+ со встроенным модулем curses." \
               "Python 3.10+ with the standard curses module is required.")"
    exit 1
fi
PY_VER="$("$PYTHON_BIN" -c 'import platform; print(platform.python_version())')"
ok "$(msg "Найден Python $PY_VER ($PYTHON_BIN)" "Found Python $PY_VER ($PYTHON_BIN)")"

# ─── Шаг 2: Проверка / установка greetd ──────────────────────────────────────
install_greetd_pkg() {
    local distro_id=""
    local distro_like=""
    if [ -r /etc/os-release ]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        distro_id="${ID:-}"
        distro_like="${ID_LIKE:-}"
    fi

    if [ "$distro_id" = "nixos" ]; then
        warn "$(msg "На NixOS пакеты и сервисы настраиваются декларативно в configuration.nix!" \
                    "On NixOS packages and services are configured declaratively in configuration.nix!")"
        echo "  services.greetd = {"
        echo "    enable = true;"
        echo "    settings.default_session = {"
        echo "      command = \"\${pkgs.python3}/bin/python3 /opt/botyaradm/main.py --greetd\";"
        echo "      user = \"greeter\";"
        echo "    };"
        echo "  };"
        exit 1
    fi

    if command -v pacman >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через pacman..." "Installing greetd via pacman...")"
        pacman -Sy --needed --noconfirm greetd
    elif [ "$distro_id" = "altlinux" ] && command -v apt-get >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через apt-get (Alt Linux)..." "Installing greetd via apt-get (Alt Linux)...")"
        apt-get update && apt-get install -y greetd
    elif command -v apt-get >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через apt..." "Installing greetd via apt...")"
        apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y greetd
    elif command -v dnf >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через dnf..." "Installing greetd via dnf...")"
        dnf install -y greetd
    elif command -v zypper >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через zypper..." "Installing greetd via zypper...")"
        zypper --non-interactive install greetd
    elif command -v xbps-install >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через xbps-install..." "Installing greetd via xbps-install...")"
        xbps-install -Sy greetd
    elif command -v apk >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через apk..." "Installing greetd via apk...")"
        apk add greetd
    elif command -v emerge >/dev/null 2>&1; then
        info "$(msg "Устанавливаю greetd через emerge..." "Installing greetd via emerge...")"
        emerge --ask=n gui-libs/greetd
    else
        err "$(msg "Не удалось определить пакетный менеджер ($distro_id $distro_like). Установи greetd вручную и запусти скрипт снова." \
                   "Could not detect package manager ($distro_id $distro_like). Please install greetd manually and re-run.")"
        exit 1
    fi
}

if ! command -v greetd >/dev/null 2>&1; then
    warn "$(msg "Демон greetd пока не установлен в системе." \
                "greetd is not installed on this system yet.")"
    if ask_yes_no "Установить пакет greetd автоматически сейчас?" \
                  "Install the greetd package automatically now?" true; then
        install_greetd_pkg
    else
        err "$(msg "Без greetd продолжить установку нельзя. См. README с командами установки под разные дистрибутивы." \
                   "Cannot proceed without greetd. See README for per-distro installation commands.")"
        exit 1
    fi
fi

if ! command -v greetd >/dev/null 2>&1; then
    err "$(msg "Не удалось найти бинарник greetd после установки." \
               "greetd binary still not found after installation.")"
    exit 1
fi
ok "$(msg "Найден демон greetd ($(command -v greetd))" "Found greetd ($(command -v greetd))")"

# ─── Определение системы инициализации ───────────────────────────────────────
INIT_SYS="unknown"
if [ -d /run/systemd/system ] || command -v systemctl >/dev/null 2>&1; then
    INIT_SYS="systemd"
elif command -v rc-update >/dev/null 2>&1; then
    INIT_SYS="openrc"
elif [ -d /var/service ] || [ -d /run/runit/service ]; then
    INIT_SYS="runit"
fi

# ─── Шаг 3: Поиск и отключение существующих DM (sddm, gdm, lightdm и др.) ────
mkdir -p "$STATE_DIR"

ACTIVE_DMS=()
PREVIOUS_DM=""

if [ "$INIT_SYS" = "systemd" ]; then
    # Проверяем симлинк display-manager.service
    if [ -L /etc/systemd/system/display-manager.service ]; then
        dm_target="$(basename "$(readlink -f /etc/systemd/system/display-manager.service)")"
        if [ -n "$dm_target" ] && [ "$dm_target" != "greetd.service" ] && [ "$dm_target" != "botyaradm.service" ]; then
            ACTIVE_DMS+=("$dm_target")
            PREVIOUS_DM="$dm_target"
        fi
    fi

    for candidate in sddm.service gdm.service gdm3.service lightdm.service ly.service ly@tty1.service ly@tty2.service lxdm.service slim.service xdm.service cosmic-greeter.service lemurs.service emptty.service botyaradm.service; do
        if systemctl is-enabled "$candidate" >/dev/null 2>&1; then
            already=false
            for existing in "${ACTIVE_DMS[@]:-}"; do
                [ "$existing" = "$candidate" ] && already=true && break
            done
            if [ "$already" = false ]; then
                ACTIVE_DMS+=("$candidate")
                if [ -z "$PREVIOUS_DM" ] && [ "$candidate" != "botyaradm.service" ]; then
                    PREVIOUS_DM="$candidate"
                fi
            fi
        fi
    done
elif [ "$INIT_SYS" = "openrc" ]; then
    for candidate in sddm gdm lightdm ly lxdm slim xdm display-manager; do
        if rc-update show default 2>/dev/null | grep -qw "$candidate"; then
            ACTIVE_DMS+=("$candidate")
            [ -z "$PREVIOUS_DM" ] && PREVIOUS_DM="$candidate"
        fi
    done
elif [ "$INIT_SYS" = "runit" ]; then
    SV_LIVE="/var/service"
    [ -d /run/runit/service ] && SV_LIVE="/run/runit/service"
    for candidate in sddm gdm lightdm ly lxdm slim xdm; do
        if [ -L "$SV_LIVE/$candidate" ]; then
            ACTIVE_DMS+=("$candidate")
            [ -z "$PREVIOUS_DM" ] && PREVIOUS_DM="$candidate"
        fi
    done
fi

# Сохраняем прошлый DM (если ещё не сохранён), чтобы --uninstall предложил вернуть его!
if [ -n "$PREVIOUS_DM" ] && [ ! -f "$STATE_DIR/previous_dm" ]; then
    printf '%s\n' "$PREVIOUS_DM" > "$STATE_DIR/previous_dm"
fi

if [ "${#ACTIVE_DMS[@]}" -gt 0 ]; then
    warn "$(msg "Обнаружены включённые дисплей-менеджеры: ${ACTIVE_DMS[*]}" \
                "Detected currently enabled display manager(s): ${ACTIVE_DMS[*]}")"
    if ask_yes_no "Отключить их автозапуск (текущая графическая сессия НЕ прервётся)?" \
                  "Disable them for next boot (your current GUI session will NOT be interrupted)?" true; then
        for dm_svc in "${ACTIVE_DMS[@]}"; do
            if [ "$INIT_SYS" = "systemd" ]; then
                systemctl disable "$dm_svc" >/dev/null 2>&1 || true
            elif [ "$INIT_SYS" = "openrc" ]; then
                rc-update del "$dm_svc" default >/dev/null 2>&1 || true
            elif [ "$INIT_SYS" = "runit" ]; then
                rm -f "/var/service/$dm_svc" "/run/runit/service/$dm_svc" 2>/dev/null || true
            fi
            ok "$(msg "Отключён автозапуск: $dm_svc" "Disabled on boot: $dm_svc")"
        done
    fi
fi

# Если выбирается VT1 в systemd — отключаем конфликт с автологином getty@tty1
if [ "$INIT_SYS" = "systemd" ] && [ "$VT_NUM" = "1" ]; then
    if [ -d /etc/systemd/system/getty@tty1.service.d ]; then
        warn "$(msg "Обнаружен override для getty@tty1 (/etc/systemd/system/getty@tty1.service.d)." \
                    "Detected getty@tty1 override (/etc/systemd/system/getty@tty1.service.d).")"
        info "$(msg "greetd сам управляет tty1 (Conflicts=getty@tty1.service), но если у вас есть автозапуск botyaradm в config.fish / .bash_profile — рекомендуем убрать его, чтобы не дублировать запуск." \
                    "greetd manages tty1 on its own; if you previously added botyaradm autostart to config.fish / .bash_profile, consider removing that block.")"
    fi
fi

# ─── Шаг 4: Установка файлов botyaradm в /opt/botyaradm ──────────────────────
if [ -f "$SCRIPT_DIR/main.py" ] && [ -f "$SCRIPT_DIR/greetd_ipc.py" ]; then
    if [ "$(realpath "$SCRIPT_DIR")" != "$(realpath -m "$INSTALL_DIR")" ]; then
        info "$(msg "Копирую файлы проекта в $INSTALL_DIR..." \
                    "Copying botyaradm files to $INSTALL_DIR...")"
        mkdir -p "$INSTALL_DIR"
        cp -a "$SCRIPT_DIR"/. "$INSTALL_DIR"/
    else
        info "$(msg "botyaradm уже находится в $INSTALL_DIR" \
                    "botyaradm is already located in $INSTALL_DIR")"
    fi
else
    if ! command -v git >/dev/null 2>&1; then
        err "$(msg "Для скачивания botyaradm требуется git. Установи git и запусти скрипт заново." \
                   "git is required to clone botyaradm. Install git and re-run.")"
        exit 1
    fi
    if [ -d "$INSTALL_DIR/.git" ]; then
        info "$(msg "Обновляю существующий репозиторий в $INSTALL_DIR..." \
                    "Updating existing repository in $INSTALL_DIR...")"
        git -C "$INSTALL_DIR" pull --ff-only || true
    else
        info "$(msg "Клонирую репозиторий botyaradm в $INSTALL_DIR..." \
                    "Cloning botyaradm repository into $INSTALL_DIR...")"
        rm -rf "$INSTALL_DIR"
        git clone "$REPO_URL" "$INSTALL_DIR"
    fi
fi

chmod 755 "$INSTALL_DIR"
[ -f "$INSTALL_DIR/fallback.sh" ] && chmod 755 "$INSTALL_DIR/fallback.sh"
[ -f "$INSTALL_DIR/xsession-wrapper.sh" ] && chmod 755 "$INSTALL_DIR/xsession-wrapper.sh"
[ -f "$INSTALL_DIR/greetd-install.sh" ] && chmod 755 "$INSTALL_DIR/greetd-install.sh"
[ -f "$INSTALL_DIR/greetd-restart.conf" ] && chmod 644 "$INSTALL_DIR/greetd-restart.conf"
ok "$(msg "Файлы botyaradm готовы в $INSTALL_DIR" "botyaradm installed in $INSTALL_DIR")"

# Создаём удобную CLI-команду /usr/local/bin/botyaradm
mkdir -p "$(dirname "$CLI_WRAPPER")"
cat > "$CLI_WRAPPER" <<EOF
#!/bin/sh
# Сгенерировано greetd-install.sh (botyaradm)
exec "$PYTHON_BIN" "$INSTALL_DIR/main.py" "\$@"
EOF
chmod 755 "$CLI_WRAPPER"
ok "$(msg "Создана команда $CLI_WRAPPER (например: botyaradm --uninstall)" \
          "Created CLI command $CLI_WRAPPER (e.g. botyaradm --uninstall)")"

# ─── Шаг 5: Пользователь greetd и папка настроек /var/lib/botyaradm ──────────
GREETD_USER=""
for candidate_user in greeter _greetd greetd; do
    if id -u "$candidate_user" >/dev/null 2>&1; then
        GREETD_USER="$candidate_user"
        break
    fi
done

if [ -z "$GREETD_USER" ]; then
    GREETD_USER="greeter"
    NOLOGIN_BIN="/usr/sbin/nologin"
    [ ! -x "$NOLOGIN_BIN" ] && NOLOGIN_BIN="/sbin/nologin"
    [ ! -x "$NOLOGIN_BIN" ] && NOLOGIN_BIN="/bin/false"
    info "$(msg "Создаю системного пользователя $GREETD_USER..." \
                "Creating system user $GREETD_USER...")"
    mkdir -p /var/lib/greetd
    useradd -r -d /var/lib/greetd -s "$NOLOGIN_BIN" "$GREETD_USER"
    chown "$GREETD_USER":"$GREETD_USER" /var/lib/greetd 2>/dev/null || true
fi

if getent group video >/dev/null 2>&1; then
    usermod -aG video "$GREETD_USER" 2>/dev/null || true
fi

GREETD_GROUP="$(id -gn "$GREETD_USER")"
mkdir -p "$STATE_DIR"

# Переносим существующие пользовательские настройки (если пользователь уже настраивал тему/язык)
CALLING_USER="${SUDO_USER:-}"
if [ -n "$CALLING_USER" ] && [ "$CALLING_USER" != "root" ]; then
    CALLING_HOME="$(getent passwd "$CALLING_USER" | cut -d: -f6 || true)"
    if [ -n "$CALLING_HOME" ] && [ -d "$CALLING_HOME/.config/botyaradm" ]; then
        for cfg_name in settings.json history.json; do
            if [ -f "$CALLING_HOME/.config/botyaradm/$cfg_name" ] && [ ! -f "$STATE_DIR/$cfg_name" ]; then
                cp "$CALLING_HOME/.config/botyaradm/$cfg_name" "$STATE_DIR/$cfg_name"
                info "$(msg "Перенесён $cfg_name из $CALLING_HOME/.config/botyaradm в $STATE_DIR" \
                            "Copied existing $cfg_name from $CALLING_HOME/.config/botyaradm to $STATE_DIR")"
            fi
        done
    fi
fi

chown -R "$GREETD_USER":"$GREETD_GROUP" "$STATE_DIR"
# Права 0777 (без sticky-бита!) + 0666 на конфиги позволяют и пользователю greeter,
# и обычному пользователю (при запуске команды `botyaradm` из TTY) работать
# с ЕДИНЫМ общим конфигом /var/lib/botyaradm без раздвоения настроек!
chmod 0777 "$STATE_DIR"
for cfg_file in "$STATE_DIR/settings.json" "$STATE_DIR/history.json" "$STATE_DIR/.last_boot_id"; do
    [ -f "$cfg_file" ] && chmod 0666 "$cfg_file" 2>/dev/null || true
done
[ -f "$STATE_DIR/previous_dm" ] && chown root:root "$STATE_DIR/previous_dm" && chmod 0644 "$STATE_DIR/previous_dm" || true
ok "$(msg "Настроена единая директория конфигов $STATE_DIR (для greetd и TTY)" \
          "Configured unified config directory $STATE_DIR (shared by greetd & TTY)")"

# ─── Шаг 6: Запись /etc/greetd/config.toml (с бэкапом) ───────────────────────
mkdir -p "$(dirname "$GREETD_CONFIG")"
if [ -f "$GREETD_CONFIG" ] && [ ! -f "$GREETD_BACKUP" ]; then
    if ! grep -q "botyaradm" "$GREETD_CONFIG" 2>/dev/null; then
        cp -a "$GREETD_CONFIG" "$GREETD_BACKUP"
        ok "$(msg "Сохранён бэкап оригинального конфига: $GREETD_BACKUP" \
                  "Saved backup of original config: $GREETD_BACKUP")"
    fi
fi

EXTRA_FLAGS="--greetd"
if [ "$NO_AUTOSTART" = true ]; then
    EXTRA_FLAGS="--greetd --no-autostart"
fi

cat > "$GREETD_CONFIG" <<EOF
# Сгенерировано botyaradm (greetd-install.sh)
# При выходе ("Выход" / Logout) из любой DE/WM greetd автоматически возвращает
# управление в botyaradm (без автовыбора сессии по таймеру).

[terminal]
vt = ${VT_NUM}

[default_session]
command = "${PYTHON_BIN} ${INSTALL_DIR}/main.py ${EXTRA_FLAGS}"
user = "${GREETD_USER}"
EOF
chmod 644 "$GREETD_CONFIG"
ok "$(msg "Записан конфиг $GREETD_CONFIG" "Wrote $GREETD_CONFIG")"

# ─── Шаг 6.1: Экран входа не «сдаётся» после 5 падений (systemd) ─────────────
# greetd запускает `botyaradm --greetd` из [default_session] как обычный
# процесс. Если гриттер завершится раньше, чем создаст сессию, greetd пишет
# "greeter exited without creating a session" и выходит, а systemd после
# 5 быстрых падений ставит юнит в failed (start-limit-hit) — VT забирает
# обычный getty, и вы оказываетесь в голом tty. Drop-in снимает лимит,
# чтобы экран входа возвращался всегда.
if [ "$INIT_SYS" = "systemd" ]; then
    GREETD_DROPIN_DIR="/etc/systemd/system/greetd.service.d"
    mkdir -p "$GREETD_DROPIN_DIR"

    if [ -f "$INSTALL_DIR/greetd-restart.conf" ]; then
        cp -f "$INSTALL_DIR/greetd-restart.conf" "$GREETD_DROPIN_DIR/restart.conf"
        chmod 644 "$GREETD_DROPIN_DIR/restart.conf"
        ok "$(msg "Добавлен drop-in greetd.service.d/restart.conf (экран входа перезапускается без лимита)" \
                  "Installed greetd.service.d/restart.conf (login screen restarts without a limit)")"
    fi

    # greetd занимает VT из `vt = N`, поэтому с ним должен конфликтовать именно
    # getty@ttyN. Штатный unit конфликтует только с getty@tty1 — при --vt 2
    # на этом VT параллельно висел бы agetty, и «выход из DE» мог показать tty.
    cat > "$GREETD_DROPIN_DIR/vt.conf" <<EOF
# Сгенерировано botyaradm (greetd-install.sh)
# Экран входа работает на tty${VT_NUM}: не даём getty занять этот VT.
[Unit]
Conflicts=getty@tty${VT_NUM}.service
EOF
    chmod 644 "$GREETD_DROPIN_DIR/vt.conf"
    ok "$(msg "getty на tty${VT_NUM} не будет конфликтовать с экраном входа" \
              "getty on tty${VT_NUM} will not conflict with the login screen")"
fi

# ─── Шаг 6.2: Вход без пароля в дисплей-менеджере (настройка require_password) ──
# В режиме greetd пароль спрашивает не botyaradm, а сам greetd: демон всегда
# создаёт PAM-сессию и запускает pam_authenticate. Поэтому выключенная настройка
# «Запрашивать пароль при входе» раньше ни на что не влияла — экран ввода пароля
# рисовал greetd.
#
# Решение: одна строка `sufficient` в начале стека `auth` сервиса greetd. Она
# вызывает pam_nopasswd.py, который смотрит настройку botyaradm и членство в
# группе botyaradm-nopasswd:
#   • настройка выключена + пользователь в группе → PAM считает вход успешным,
#     и пароль вообще не запрашивается;
#   • настройка включена или пользователь не в группе → скрипт возвращает 1,
#     PAM продолжает обычную проверку пароля (прежнее поведение).
#
# Группа нужна как защита от эскалации прав: /var/lib/botyaradm/settings.json
# доступен на запись обычным пользователям (общий конфиг проекта), поэтому без
# группы любой локальный пользователь мог бы выключить пароль и войти root'ом.
# Членство в группе меняет только root, а root в неё не добавляется никогда.
PAM_SERVICE_FILE="/etc/pam.d/${GREETD_PAM_SERVICE}"
NOPASSWD_GROUP="botyaradm-nopasswd"
PAM_HOOK_LINE="auth       sufficient pam_exec.so quiet ${PYTHON_BIN} ${INSTALL_DIR}/pam_nopasswd.py"

install_passwordless_hook() {
    if [ ! -f "$PAM_SERVICE_FILE" ]; then
        warn "$(msg "Не найден $PAM_SERVICE_FILE — вход без пароля в greetd недоступен (пароль всегда будет запрашиваться)." \
                  "No $PAM_SERVICE_FILE — passwordless login in greetd is unavailable (a password will always be asked).")"
        return 0
    fi

    # pam_exec.so обязателен; на нормальных системах он есть в libpam-modules.
    # Каталоги модулей различаются: /lib/security (Debian старых версий),
    # /usr/lib/x86_64-linux-gnu/security (Debian/Ubuntu), /usr/lib64/security
    # (Fedora/openSUSE), /usr/lib/security (Arch).
    pam_exec_ok=false
    for pam_dir in /lib/security /lib64/security /lib/*/security \
                   /usr/lib/security /usr/lib64/security /usr/lib/*/security; do
        if [ -f "${pam_dir}/pam_exec.so" ]; then
            pam_exec_ok=true
            break
        fi
    done
    if [ "$pam_exec_ok" != true ]; then
        warn "$(msg "Не найден pam_exec.so — вход без пароля в greetd недоступен (установите libpam-modules)." \
                  "pam_exec.so not found — passwordless login in greetd is unavailable (install libpam-modules).")"
        return 0
    fi

    # Бэкап оригинального файла PAM (один раз, чтобы не затереть чистую копию).
    if [ ! -f "${PAM_SERVICE_FILE}.bak.botyaradm" ] && ! grep -q "pam_nopasswd.py" "$PAM_SERVICE_FILE" 2>/dev/null; then
        cp -a "$PAM_SERVICE_FILE" "${PAM_SERVICE_FILE}.bak.botyaradm"
    fi

    # Идемпотентно: сначала убираем прежние наши строки, потом вставляем одну.
    grep -v "pam_nopasswd.py" "${PAM_SERVICE_FILE}.bak.botyaradm" > "$PAM_SERVICE_FILE.tmp"
    # Строку-заголовок «#%PAM-1.0» оставляем самой первой: её ожидают
    # pam-auth-update и другие дистрибутивные инструменты.
    header=""
    if head -n 1 "$PAM_SERVICE_FILE.tmp" | grep -q '^#%PAM'; then
        header="$(head -n 1 "$PAM_SERVICE_FILE.tmp")"
        tail -n +2 "$PAM_SERVICE_FILE.tmp" > "$PAM_SERVICE_FILE.body"
    else
        cp "$PAM_SERVICE_FILE.tmp" "$PAM_SERVICE_FILE.body"
    fi
    {
        if [ -n "$header" ]; then
            echo "$header"
        fi
        echo "# ── botyaradm: вход без пароля, если в настройках выключен запрос пароля ──"
        echo "# Управляется greetd-install.sh / botyaradm --uninstall. Вручную не правьте."
        echo "$PAM_HOOK_LINE"
        cat "$PAM_SERVICE_FILE.body"
    } > "$PAM_SERVICE_FILE.new"
    mv "$PAM_SERVICE_FILE.new" "$PAM_SERVICE_FILE"
    rm -f "$PAM_SERVICE_FILE.tmp" "$PAM_SERVICE_FILE.body"
    chmod 644 "$PAM_SERVICE_FILE"
    chown root:root "$PAM_SERVICE_FILE"
    ok "$(msg "Вход без пароля в greetd настроен ($PAM_SERVICE_FILE)" \
              "Passwordless login for greetd configured ($PAM_SERVICE_FILE)")"

    # Группа + все обычные пользователи (uid>=1000, настоящий shell).
    if ! getent group "$NOPASSWD_GROUP" >/dev/null 2>&1; then
        groupadd "$NOPASSWD_GROUP" 2>/dev/null || true
    fi
    local added=0
    while IFS=: read -r _name _pw _uid _gid _gecos _home _shell; do
        [ "$_uid" -ge 1000 ] 2>/dev/null || continue
        [ "$_uid" -lt 60000 ] 2>/dev/null || continue
        case "$_shell" in
            */nologin|*/false|"") continue ;;
        esac
        if ! id -nG "$_name" 2>/dev/null | tr ' ' '\n' | grep -qx "$NOPASSWD_GROUP"; then
            usermod -aG "$NOPASSWD_GROUP" "$_name" 2>/dev/null && added=$((added + 1))
        fi
    done < <(getent passwd)
    ok "$(msg "Группа $NOPASSWD_GROUP готова (добавлено пользователей: $added)" \
              "Group $NOPASSWD_GROUP ready ($added users added)")"
    info "$(msg "Настройка «Запрашивать пароль при входе» теперь работает и в greetd: выкл. — вход без пароля, вкл. — с паролем." \
                "The 'Ask for password at login' setting now works in greetd too: off — passwordless, on — with password.")"
}

install_passwordless_hook

# ─── Шаг 7: Правило Polkit для кнопок питания [p] на экране входа ────────────
if [ -d /etc/polkit-1/rules.d ] || command -v pkaction >/dev/null 2>&1; then
    mkdir -p /etc/polkit-1/rules.d
    cat > "$POLKIT_RULE" <<EOF
// Разрешает пользователю greetd (${GREETD_USER}) управлять питанием из меню [p] botyaradm
polkit.addRule(function(action, subject) {
    if (subject.user == "${GREETD_USER}" && (
        action.id == "org.freedesktop.login1.power-off" ||
        action.id == "org.freedesktop.login1.power-off-multiple-sessions" ||
        action.id == "org.freedesktop.login1.reboot" ||
        action.id == "org.freedesktop.login1.reboot-multiple-sessions" ||
        action.id == "org.freedesktop.login1.suspend" ||
        action.id == "org.freedesktop.login1.suspend-multiple-sessions"
    )) {
        return polkit.Result.YES;
    }
});
EOF
    chmod 644 "$POLKIT_RULE"
    ok "$(msg "Добавлено правило Polkit для меню питания [p] ($POLKIT_RULE)" \
              "Installed Polkit rule for power menu [p] ($POLKIT_RULE)")"
fi

# ─── Шаг 8: Включение сервиса greetd ─────────────────────────────────────────
if [ "$INIT_SYS" = "systemd" ]; then
    systemctl daemon-reload
    systemctl enable --force greetd.service
    ok "$(msg "Сервис greetd.service включён в systemd!" \
              "greetd.service enabled in systemd!")"
elif [ "$INIT_SYS" = "openrc" ]; then
    rc-update add greetd default
    ok "$(msg "Сервис greetd добавлен в автозагрузку OpenRC!" \
              "greetd added to OpenRC default runlevel!")"
elif [ "$INIT_SYS" = "runit" ]; then
    SV_SRC="/etc/sv/greetd"
    [ -d /etc/runit/sv/greetd ] && SV_SRC="/etc/runit/sv/greetd"
    SV_DEST="/var/service"
    [ -d /run/runit/service ] && SV_DEST="/run/runit/service"
    ln -sfn "$SV_SRC" "$SV_DEST/greetd"
    ok "$(msg "Сервис greetd включён в runit!" \
              "greetd enabled in runit!")"
else
    warn "$(msg "Система инициализации не распознана автоматически — включи демон greetd вручную." \
                "Could not auto-detect init system — please enable the greetd daemon manually.")"
fi

echo ""
if [ "$UI_LANG" = "en" ]; then
    echo "${C_BOLD}${C_GREEN}🎉 Installation complete!${C_RESET}"
    echo "  • Unified config directory:     ${STATE_DIR}"
    echo "  • Reboot your computer to launch botyaradm via greetd on tty${VT_NUM}."
    echo "  • Clicking 'Logout' in your DE/WM will return straight to botyaradm (without auto-launch timeout)."
    echo "  • Re-run setup wizard anytime:  botyaradm --setup"
    echo "  • Uninstall anytime:            botyaradm --uninstall"
else
    echo "${C_BOLD}${C_GREEN}🎉 Установка успешно завершена!${C_RESET}"
    echo "  • Единая папка конфигов: ${STATE_DIR} (общая и для greetd, и для команды botyaradm в TTY)."
    echo "  • Перезагрузи компьютер — на tty${VT_NUM} запустится botyaradm через greetd."
    echo "  • При нажатии «Выход» (Logout) в любой DE/WM управление вернётся в botyaradm (без автовыбора по таймеру)."
    echo "  • Удалить botyaradm и вернуть прошлый DM можно в любой момент командой:"
    echo "      botyaradm --uninstall"
fi
echo ""
