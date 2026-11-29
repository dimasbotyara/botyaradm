#!/bin/sh
# ──────────────────────────────────────────────────────────────────────────────
# xsession-wrapper.sh — Запуск X11-сессии для botyaradm в режиме greetd.
#
# Вызывается демоном greetd уже от имени целевого пользователя (с открытой
# PAM/systemd-logind сессией на активном VT). Создаёт ~/.xinitrc.botyaradm,
# подгружает /etc/X11/xinit/xinitrc.d (D-Bus / systemd --user), ~/.Xresources
# и ~/.xprofile, после чего передаёт управление в startx.
# ──────────────────────────────────────────────────────────────────────────────

SESSION_CMD="$1"
if [ -z "$SESSION_CMD" ]; then
    echo "[botyaradm] Ошибка: не передана команда запуска X11-сессии." >&2
    exit 1
fi

XINITRC="$HOME/.xinitrc.botyaradm"

cat > "$XINITRC" <<EOF
#!/bin/sh
# Сгенерировано botyaradm — не редактируйте вручную!
# Этот файл перезаписывается при каждом запуске.

if [ -d /etc/X11/xinit/xinitrc.d ]; then
    for f in /etc/X11/xinit/xinitrc.d/?*.sh; do
        [ -x "\$f" ] && . "\$f"
    done
    unset f
fi

if [ -f "\$HOME/.Xresources" ]; then
    xrdb -merge "\$HOME/.Xresources"
fi

if [ -f "\$HOME/.xprofile" ]; then
    . "\$HOME/.xprofile"
fi

exec $SESSION_CMD
EOF

chmod 755 "$XINITRC"
exec startx "$XINITRC"
