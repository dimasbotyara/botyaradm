<p align="center">
  <img src="assets/banner-en.svg" alt="botyaradm banner" width="100%"/>
</p>

<p align="center">
  <strong>🇬🇧 English</strong> | <a href="README.ru.md">🇷🇺 Русский</a>
</p>

---

# 🖥️ botyaradm

**botyaradm** is a lightweight, fast, and cozy **TTY display manager / session launcher** for Linux written in pure Python using the built-in `curses` library.

It runs directly on **system Python** with **zero third-party dependencies** — no `venv`, no `pyenv`, no `pip install`, and nothing to break when Python or system packages upgrade! 🚀

---

## ✨ Features

- 🧱 **Zero External Dependencies** — built purely on the Python standard library (`curses`, `json`, `pathlib`, `configparser`, `shutil`, `pwd`). The [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) search library is vendored right into the repo (MIT) and is itself dependency-free — nothing to `pip install`.
- 🎨 **Clean ASCII `curses` TUI & 39 Color Themes** — renders crisp ASCII box borders, logo, session type badges (`[X11]`, `[Wayland]`, `[TTY]`), live clock, and adaptive layout for both large terminals and classic 80×24 Linux TTYs. Includes 39 built-in themes (**Ayu Dark/Mirage/Light**, **Gruvbox Dark/Material/Light/Dark Hard**, **Pacman (Arch Linux)**, **Catppuccin Mocha/Macchiato/Frappé/Latte**, **Dracula**, **Nord**, **Tokyo Night/Storm**, **One Dark/Light**, **Monokai Pro**, **Solarized Dark/Light**, **Everforest**, **Kanagawa/Dragon**, **Rosé Pine/Dawn**, **Synthwave '84**, **Cyberpunk**, **Matrix**, **Oxocarbon**, **Amber CRT**, **GitHub Dark**, **Night Owl**, **Palenight**, **Horizon**, **Nightfox**, **Modus Operandi**, **Monochrome**) with 256-color and 8-color TTY fallback!
- 🧙 **Interactive First-Run Setup Wizard** — automatically launches on first run (or anytime via `--setup`):
  - **User selection mode**: if multiple human users exist, choose whether to always ask on login or pick a default user (with 1 user, it is selected automatically).
  - **Password prompt**: optionally require system password verification (via PAM / `su`) before showing the session menu.
  - **Live theme preview**: browse all 39 themes with instant live recoloring.
- 🌐 **Interface Language Switch (Русский / English)** — switch language right inside Settings (`←/→` or `Enter`) or on the first step of the Setup Wizard; immediately translates every menu, theme description, ASCII logo style, and time-of-day greeting.
- ⚙️ **Full Settings Menu (`w`)** — press `w` in the main menu anytime to change the theme, theme schedule, hidden themes, interface language, ASCII logo style, UI toggles, user handling, default user, and password prompt in one list — no wizard steps, changes apply and save instantly. Includes quick fuzzy search (`/`).
- 🕐 **Time-of-Day Theme Schedule Across All Menus** — a dedicated menu with a 24-hour schedule (`00:00`…`23:00`, or `12:00 AM`…`11:00 PM` in 12h mode) and one-click schedule presets. On any hour pick **"Без изменений"** (no change), **"Установленная тема в приложении"** (app's base theme), a random mode, or any concrete theme with live preview. Works across **every** menu (main menu, settings, schedule, user picker, password prompt, power menu, setup wizard) and switches live when a new hour begins.
- 🙈 **Hide Themes** — a multi-select **"Скрывать темы"** setting to hide all light or all dark themes, random modes, whole families (or their light/dark subsets), or individual themes (with `/` search). Hidden themes are omitted from pickers and excluded from random theme pools.
- 🎲 **Random Themes** — "Random", "Random (light only)", "Random (dark only)", plus random themes by family (**Ayu**, **Gruvbox**, **Catppuccin**, **Tokyo Night**, **One**, **Solarized**, **Kanagawa**, **Rosé Pine**) — light or dark variants included. Available both in the main theme picker and in the hourly schedule. A random theme stays stable within the hour, changes with each new hour/day, and respects hidden themes.
- 🔎 **Theme & Settings Search** — in any theme picker, in Hide Themes, and in Settings press `/` and start typing: the list filters as you type. Powered by the vendored [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) library (fuzzy matching + `ё`/`е` normalization + **keyboard-layout fixing**: `тщкв` → `nord`, `gruvboks` → Gruvbox). `Enter` selects, `Esc` cancels the search.
- ⏻ **Power Menu (`p`)** — reboot, poweroff, or suspend directly from the main menu with confirmation.
- 🖼️ **ASCII Logo Collection** — built-in styles (`classic`, `block`, `slant`, `mini`, `cyber`, `linux`, `cat`, `arch`) plus a custom ASCII text generator (up to 12 characters, Latin & Cyrillic).
- 🔄 **Auto-Restart After Update** — the `git pull` update check in Settings automatically restarts botyaradm when an update actually changed files, applying the new code with no manual steps.
- 🕰️ **Proper 12h Clock** — the clock shows a correct `AM`/`PM` suffix in any locale (previously the suffix vanished in the Russian `ru_RU.UTF-8` locale due to `strftime("%p")` behavior).
- 🧹 **Always-Clean Terminal Before & After** — automatically clears the terminal before starting the TUI and upon exiting or launching a session.
- 🔍 **Automatic DE/WM Detection** — scans `/usr/share/xsessions/*.desktop`, `/usr/share/wayland-sessions/*.desktop`, and falls back to 35+ known DE/WM binaries in `PATH` (`KNOWN_SESSIONS`).
- ⚡ **Smart History & Sorting** — atomically tracks launch counts and timestamps in `~/.config/botyaradm/history.json`, placing your most recently and frequently used sessions at the top.
- ⏱️ **Live Auto-Launch Countdown** — automatically starts your last used DE/WM after a configurable timeout (default `5` seconds) with a real-time ASCII progress bar (`[########..]`); press any key to cancel.
- 💬 **100+ Time-of-Day Greetings** — displays non-repeating Russian greetings tailored to night, early morning, morning, day, evening, and late evening.
- 🚀 **X11, Wayland & TTY Support**:
  - **X11**: generates `~/.xinitrc.botyaradm` (loading `~/.Xresources` and `~/.xprofile` without touching your `~/.xinitrc`) and replaces the process via `startx`.
  - **Wayland**: exports `XDG_SESSION_TYPE=wayland` and executes the compositor directly.
  - **TTY**: drops cleanly back into your shell anytime.
- 🛡️ **Built-in Bash Emergency Fallback** — includes [`fallback.sh`](fallback.sh) with zero Python dependencies in case Python fails to start.

---

## 📁 Project Structure

```text
botyaradm/
├── assets/
│   ├── banner-en.svg    # 🎨 English README banner
│   └── banner-ru.svg    # 🎨 Russian README banner
├── main.py              # 🚪 Entry point, terminal clear & flow orchestration
├── menu.py              # 🖥️ Interactive curses TUI (sessions, user picker, password)
├── setup_wizard.py      # 🧙 First-run setup wizard with live theme preview
├── settings_menu.py     # ⚙️ Full settings menu (`w`), instant apply & save
├── themes.py            # 🎨 39 color themes (256-color + 8-color TTY fallback)
├── fuzzy_search.py      # 🔎 Theme search on top of botyaramatch (substring + fuzzy + layout)
├── botyaramatch/        # 📦 Vendored fuzzy-matching library (MIT)
├── auth.py              # 🔐 System user detection & PAM/su password check
├── settings.py          # 💾 Persistent settings (~/.config/botyaradm/settings.json)
├── tui_utils.py         # 🧹 Terminal clearing & shared curses helpers
├── detector.py          # 🔍 .desktop scanner & X11/Wayland/PATH detection
├── history.py           # 📊 Atomic launch history & session sorting
├── launcher.py          # 🚀 Session launcher (startx / Wayland / TTY)
├── greetings.py         # 💬 100+ time-of-day greetings
├── config.py            # ⚙️ User, timeout, paths, and curses UI settings
├── fallback.sh          # 🛟 Emergency bash menu if Python fails
└── LICENSE              # 📄 MIT License
```

---

## 📦 Requirements

- 🐍 **Python 3.10+** (system Python with standard `curses` module — no `venv` or `pip` needed)
- 🖼️ **For X11 sessions**: `startx` (`xorg-xinit`)
- 🪟 **For Wayland sessions**: your Wayland compositor (e.g. `hyprland`, `sway`, `river`, `labwc`, `wayfire`)

---

## 📍 Where to Install (Recommended Paths)

Choose the installation directory based on how you use your machine:

| Scenario | Recommended Path | Notes |
| --- | --- | --- |
| 👤 **Single user / TTY1 autologin** *(recommended)* | `~/.config/botyaradm` | Keeps everything neat inside your user config directory alongside `~/.config/fish`, no `sudo` required. |
| 👥 **Multi-user / System-wide DM** | `/opt/botyaradm` | Accessible by all system users and root `systemd` services. |

---

## 🛠️ Installation & Autologin Tutorial

### Step 1: Clone the Repository

For a single-user setup (recommended):

```bash
git clone https://github.com/dimasbotyara/botyaradm.git ~/.config/botyaradm
chmod +x ~/.config/botyaradm/fallback.sh
```

Verify system Python works (no virtual environment required):

```bash
python3 --version
```

> 💡 On the first launch, `botyaradm` will automatically start the **Setup Wizard** to configure user selection, optional password prompt, and your favorite theme. You can change everything later by pressing `w` in the menu (opens the **Settings** screen), or re-run the wizard with `python3 ~/.config/botyaradm/main.py --setup`.

---

### Method 1: TTY1 Autologin + Fish Shell *(Recommended)* 🐟

This is the cleanest setup for personal workstations (e.g. Arch Linux): `systemd` logs you into `tty1` automatically, and `fish` launches `botyaradm` on login.

#### 1.1 Enable `tty1` autologin in `systemd`

Run:

```bash
sudo systemctl edit getty@tty1
```

Add the following (replace `your_username` with your Linux username):

```ini
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin your_username --noclear %I $TERM
```

#### 1.2 Add `botyaradm` to `~/.config/fish/config.fish`

```fish
if status is-interactive
    # Commands to run in interactive sessions can go here
end

if status is-login
    if test -z "$DISPLAY" -a -z "$WAYLAND_DISPLAY" -a "$XDG_VTNR" = "1"
        set -l BOTYARADM_DIR "$HOME/.config/botyaradm"
        set -l BOTYARADM_MAIN "$BOTYARADM_DIR/main.py"
        set -l BOTYARADM_FALLBACK "$BOTYARADM_DIR/fallback.sh"

        if command -q python3; and test -f "$BOTYARADM_MAIN"
            python3 "$BOTYARADM_MAIN"

            # If Python exited with an error, fall back to bash menu
            if test $status -ne 0; and test -f "$BOTYARADM_FALLBACK"
                bash "$BOTYARADM_FALLBACK"
            end
        else if test -f "$BOTYARADM_FALLBACK"
            bash "$BOTYARADM_FALLBACK"
        else
            echo "[botyaradm] Neither Python nor fallback.sh found."
            echo "[botyaradm] Starting startx directly..."
            exec startx
        end
    end
end
```

---

### Method 2: TTY1 Autologin + Bash / Zsh 🐚

If you use `bash` (`~/.bash_profile`) or `zsh` (`~/.zprofile`), enable `getty@tty1` autologin as shown above and add:

```bash
if [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ] && [ "${XDG_VTNR:-0}" -eq 1 ]; then
    BOTYARADM_DIR="$HOME/.config/botyaradm"
    if command -v python3 >/dev/null 2>&1 && [ -f "$BOTYARADM_DIR/main.py" ]; then
        python3 "$BOTYARADM_DIR/main.py" || bash "$BOTYARADM_DIR/fallback.sh"
    elif [ -f "$BOTYARADM_DIR/fallback.sh" ]; then
        bash "$BOTYARADM_DIR/fallback.sh"
    else
        exec startx
    fi
fi
```

---

### Method 3: System-Wide `systemd` Service (No Shell Autologin) ⚙️

If you want `botyaradm` to act as a **true multi-user display manager** on `tty1` (great with the Setup Wizard's *Ask user on login* + *Password prompt* options):

1. Install into `/opt/botyaradm`:
   ```bash
   sudo git clone https://github.com/dimasbotyara/botyaradm.git /opt/botyaradm
   sudo chmod +x /opt/botyaradm/fallback.sh
   ```
2. Create `/etc/systemd/system/botyaradm.service`:
   ```ini
   [Unit]
   Description=botyaradm TTY Display Manager
   After=systemd-user-sessions.service plymouth-quit-wait.service
   Conflicts=getty@tty1.service

   [Service]
   Type=idle
   ExecStart=/usr/bin/python3 /opt/botyaradm/main.py
   StandardInput=tty
   StandardOutput=tty
   TTYPath=/dev/tty1
   TTYReset=yes
   TTYVHangup=yes
   Restart=on-failure

   [Install]
   WantedBy=multi-user.target
   ```
3. Enable the service (make sure no conflicting DM like `gdm`/`sddm`/`lightdm` is enabled):
   ```bash
   sudo systemctl disable getty@tty1
   sudo systemctl enable botyaradm.service
   ```

---

### Method 4: Manual Launch from Any TTY 💻

You can always launch `botyaradm` manually whenever you're in a TTY:

```bash
python3 ~/.config/botyaradm/main.py
```

Or add a convenient alias in your shell config (`fish`: `alias dm="python3 ~/.config/botyaradm/main.py"`).

---

## ⌨️ Controls

| Key | Action |
| --- | --- |
| `↑` / `↓` or `k` / `j` | Move selection up / down (with wrap-around) |
| `1` – `9`, `0` | Quick-launch items 1–10 immediately |
| `Home` / `End` or `g` / `G` | Jump to first / last item |
| `PgUp` / `PgDn` | Scroll page up / down |
| `Enter` | Launch selected DE/WM |
| `w` | Open the Settings menu (theme, schedule, hidden themes, user, password) |
| `p` | Open the Power menu (reboot / poweroff / suspend) |
| `/` | Search themes, theme filters, or settings (`botyaramatch`) |
| `Any key` (during timer) | Cancel auto-launch countdown |
| `q` / `Esc` / `Ctrl+C` | Exit cleanly into TTY |

---

## 🕐 Time-of-Day Theme Schedule

botyaradm can automatically switch the color theme depending on the hour of day.

1. In the main menu press `w` to open **Settings**.
2. Select **"Темы по времени (расписание)"** (Time-of-day themes) and press `Enter`.
3. In the schedule menu:
   - the first row is the **"Use theme schedule"** toggle (`Enter` or `Space` — on/off);
   - then 24 hour rows: `00:00`, `01:00`, … `23:00` (in 12h mode — `12:00 AM`, `01:00 AM`, … `11:00 PM`);
   - press `Enter` on any hour to choose the theme for that hour;
   - **"Готовые пресеты расписания"** — apply ready-made schedules in one click;
   - the last row clears all hours.
4. The theme picker offers:
   - **"Без изменений" (No change)** — keep the previous hour's theme (the default);
   - **"Установленная тема в приложении"** — revert to the app's configured base theme;
   - **random modes**: "Random theme", "Random (light only)", "Random (dark only)";
   - **random family themes**: "Random: Catppuccin", "Random light: Gruvbox", "Random dark: Ayu", etc.;
   - any of the visible (non-hidden) concrete themes.

Every choice has a live color preview as you scroll with the arrow keys.

Notes:
- **"No change" inherits cyclically**: an unassigned hour takes the theme of the nearest previous assigned hour (wrapping past midnight: `0 → 23 → 22 → …`). For example, set `08:00 = Catppuccin Latte` and `20:00 = Catppuccin Mocha` and you get light Latte from 08:00 to 19:00 and dark Mocha from 20:00 to 07:00. If no hour is assigned at all, the base theme from Settings is used.
- An inherited hour shows exactly the same theme as its source: a random theme is resolved against the assigned hour, so "No change" does not re-roll a new random theme.
- A random theme is chosen deterministically from a "date + hour" seed, so it stays stable within the hour (the menu does not flicker between themes) and changes with each new hour or day.
- The base theme (**"Тема оформления"**) can also be random — all random modes are available in its picker, just like in the schedule.
- The schedule applies live: leave the main menu open and the interface recolors automatically when an assigned hour begins.
- Schedule settings are stored in `~/.config/botyaradm/settings.json` (`theme_schedule_enabled` and `theme_schedule`).

---

## 🔎 Theme Search

Every theme picker (base theme, hourly schedule, first-run wizard) supports search:

1. Press `/` — a search line appears.
2. Start typing a theme name (or part of it) — the list filters as you type, and the live preview shows the theme under the cursor.
3. `↑`/`↓` navigate the matches, `Enter` selects, `Backspace` deletes a character, `Esc` cancels the search and restores the full list.

Search is powered by the vendored [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) library (MIT, bundled in the repo, no external dependencies):

- **Fuzzy matching** (Levenshtein + trigrams) tolerates typos: `gruvboks` → Gruvbox, `nrd` → Nord.
- **Substring & prefix** matching: `cat` → Catppuccin, `mocha` → Catppuccin Mocha.
- **`ё`/`е` and case normalization** — `Ёлка` and `елка` are treated identically.
- **Keyboard-layout fixing** — typed in the wrong layout? Search still understands: `тщкв` → `nord`, `руддщ` → `hello`.
- **Description search** — e.g. `янтарь` (amber) finds themes with an amber accent.

---

## ⚙️ Configuration (`config.py`)

Key options in [`config.py`](config.py):

- `USERNAME` — fallback name used before Setup Wizard selects a system user.
- `AUTO_SELECT_TIMEOUT` — seconds before auto-launching the last used session (`0` disables auto-launch).
- `SHOW_ASCII_LOGO` — toggle the ASCII header banner in the TUI.
- `SHOW_SESSION_TYPE` — show `[X11]`, `[Wayland]`, and `[TTY]` tags.
- `SHOW_STATUS_BAR` — show clock, username, and detected session count.
- `DEFAULT_THEME` — default theme ID before running the Setup Wizard (`"botyaradm_classic"`).
- `KNOWN_SESSIONS` — fallback command-to-name dictionary for DEs/WMs without `.desktop` files.

---

## 📄 License

Licensed under the [MIT License](LICENSE).
