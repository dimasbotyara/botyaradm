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

- 🤝 **Full `greetd` Support (Primary Installation Method)** — native `greetd` IPC protocol implementation (`$GREETD_SOCK`) in pure Python standard library (`socket`, `struct`, `json`). Comes with an automated setup script [`greetd-install.sh`](greetd-install.sh)!
- 🔁 **Smart Return on DE Logout (No Auto-Launch Timeout)** — when you click **"Logout"** inside your DE/WM, `greetd` brings you straight back to `botyaradm`, and `botyaradm` detects that a session already ran during the current boot (`boot_id`) and **automatically disables the auto-launch countdown timer** so you aren't thrown right back into the same DE after 5 seconds!
- 🗑️ **Clean One-Command Uninstaller (`--uninstall`)** — `--uninstall` detects and cleans up every installation method (`greetd`, `systemd` service, `getty@tty1` autologin, `fish`/`bash`/`zsh` profile blocks, `/opt/botyaradm`, `~/.config/botyaradm`, `/var/lib/botyaradm`), **verifies which Display Managers are actually installed** (`sddm`, `gdm`, `lightdm`, `ly`, `lxdm`, etc.), and lets you re-enable any of them — or leave a clean plain TTY login!
- 🧱 **Zero External Dependencies** — built purely on the Python standard library (`curses`, `json`, `socket`, `struct`, `pathlib`, `configparser`, `shutil`, `pwd`). The [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) search library is vendored right into the repo (MIT) and is itself dependency-free — nothing to `pip install`.
- 🎨 **Clean ASCII `curses` TUI & 39 Color Themes** — renders crisp ASCII box borders, logo, session type badges (`[X11]`, `[Wayland]`, `[TTY]`), live clock, and adaptive layout for both large terminals and classic 80×24 Linux TTYs. Includes 39 built-in themes (**Ayu Dark/Mirage/Light**, **Gruvbox Dark/Material/Light/Dark Hard**, **Pacman (Arch Linux)**, **Catppuccin Mocha/Macchiato/Frappé/Latte**, **Dracula**, **Nord**, **Tokyo Night/Storm**, **One Dark/Light**, **Monokai Pro**, **Solarized Dark/Light**, **Everforest**, **Kanagawa/Dragon**, **Rosé Pine/Dawn**, **Synthwave '84**, **Cyberpunk**, **Matrix**, **Oxocarbon**, **Amber CRT**, **GitHub Dark**, **Night Owl**, **Palenight**, **Horizon**, **Nightfox**, **Modus Operandi**, **Monochrome**) with 256-color and 8-color TTY fallback!
- 🧙 **Interactive First-Run Setup Wizard** — automatically launches on first run (or anytime via `--setup`):
  - **User selection mode**: if multiple human users exist, choose whether to always ask on login or pick a default user (with 1 user, it is selected automatically).
  - **Password prompt**: supports system PAM authentication via `greetd` IPC, `libpam`, and `su`.
  - **Live theme preview**: browse all 39 themes with instant live recoloring.
- 🌐 **Interface Language Switch (Русский / English)** — switch language right inside Settings (`←/→` or `Enter`) or on the first step of the Setup Wizard; immediately translates every menu, theme description, ASCII logo style, and time-of-day greeting.
- ⚙️ **Full Settings Menu (`w`)** — press `w` in the main menu anytime to change the theme, theme schedule, hidden themes, interface language, ASCII logo style, UI toggles, user handling, default user, and password prompt in one list — no wizard steps, changes apply and save instantly. Includes quick fuzzy search (`/`).
- 🕐 **Time-of-Day Theme Schedule Across All Menus** — a dedicated menu with a 24-hour schedule (`00:00`…`23:00`, or `12:00 AM`…`11:00 PM` in 12h mode) and one-click schedule presets. On any hour pick **"No change"**, **"App's configured theme"**, a random mode, or any concrete theme with live preview. Works across **every** menu and switches live when a new hour begins.
- 🙈 **Hide Themes** — a multi-select **"Hide themes"** setting to hide all light or all dark themes, random modes, whole families (or their light/dark subsets), or individual themes (with `/` search). Hidden themes are omitted from pickers and excluded from random theme pools.
- 🎲 **Random Themes** — "Random", "Random (light only)", "Random (dark only)", plus random themes by family (**Ayu**, **Gruvbox**, **Catppuccin**, **Tokyo Night**, **One**, **Solarized**, **Kanagawa**, **Rosé Pine**) — light or dark variants included.
- 🔎 **Theme & Settings Search** — in any theme picker, in Hide Themes, and in Settings press `/` and start typing: the list filters as you type. Powered by the vendored [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) library (fuzzy matching + `ё`/`е` normalization + **keyboard-layout fixing**: `тщкв` → `nord`, `gruvboks` → Gruvbox).
- ⏻ **Power Menu (`p`)** — reboot, poweroff, or suspend directly from the main menu with confirmation.
- 🖼️ **ASCII Logo Collection** — built-in styles (`classic`, `block`, `slant`, `mini`, `cyber`, `linux`, `cat`, `arch`) plus a custom ASCII text generator (up to 12 characters, Latin & Cyrillic).
- 🔄 **Auto-Restart After Update** — the `git pull` update check in Settings automatically restarts botyaradm when an update actually changed files, applying the new code with no manual steps.
- 🕰️ **Proper 12h Clock** — displays a reliable `AM`/`PM` suffix regardless of system locale.
- 🧹 **Always-Clean Terminal Before & After** — automatically clears the terminal before starting the TUI and upon exiting or launching a session.
- 🔍 **Automatic DE/WM Detection** — scans `/usr/share/xsessions/*.desktop`, `/usr/share/wayland-sessions/*.desktop`, and falls back to 35+ known DE/WM binaries in `PATH` (`KNOWN_SESSIONS`).
- ⚡ **Smart History & Sorting** — atomically tracks launch counts and timestamps in `history.json`, placing your most recently and frequently used sessions at the top with a `*last` marker; the **user list is sorted the same way** — whoever logged in last comes first (history lives in `users.json`).
- ⏱️ **Live Auto-Launch Countdown** — on initial boot, automatically starts your last used DE/WM after a configurable timeout (default `5` seconds) with a real-time ASCII progress bar (`[########..]`); press any key to cancel, and **automatically suppressed when returning after DE logout**.
- 💬 **100+ Time-of-Day Greetings** — displays non-repeating greetings tailored to night, early morning, morning, day, evening, and late evening.
- 🚀 **X11, Wayland & TTY Support** — every session carries an `[X11]` / `[Wayland]` / `[TTY]` badge in the menu (including the "Hide DE/WM" list in Settings):
  - **X11**: generates `~/.xinitrc.botyaradm` (loading `~/.Xresources` and `~/.xprofile` without touching your `~/.xinitrc`) and starts Xorg via `startx`.
  - **Wayland**: exports `XDG_SESSION_TYPE=wayland` and executes the compositor in a clean login shell environment.
  - **TTY**: opens the user's interactive login shell (under `greetd`) or drops cleanly back into your shell.
- 🔤 **Crisp Cyrillic TTY Font Guide** — a dedicated section below on picking and installing a beautiful Cyrillic-capable console font (**Terminus**) on Arch, Fedora, Debian/Ubuntu, openSUSE, Void, Alpine, Gentoo, ALT and NixOS, with `/etc/vconsole.conf`, Debian's `console-setup`, size tips for HiDPI, and a troubleshooting table.
- 🛡️ **Built-in Bash Emergency Fallback** — includes [`fallback.sh`](fallback.sh) with zero Python dependencies in case Python fails to start.

---

## 📁 Project Structure

```text
botyaradm/
├── assets/
│   ├── banner-en.svg    # 🎨 English README banner
│   └── banner-ru.svg    # 🎨 Russian README banner
├── main.py              # 🚪 Entry point, CLI flags, auth & launch orchestration
├── greetd_ipc.py        # 🤝 greetd IPC protocol ($GREETD_SOCK) & logout boot detector
├── greetd-install.sh    # 🛠️ Automated installer & configurator for greetd + botyaradm
├── greetd-restart.conf  # 🛟 systemd drop-in: login screen restarts without a limit
├── uninstaller.py       # 🗑️ App uninstaller (--uninstall) & Display Manager restorer
├── menu.py              # 🖥️ Interactive curses TUI (sessions, user picker, password)
├── setup_wizard.py      # 🧙 First-run setup wizard with live theme preview
├── settings_menu.py     # ⚙️ Full settings menu (`w`), instant apply & save
├── themes.py            # 🎨 39 color themes (256-color + 8-color TTY fallback)
├── fuzzy_search.py      # 🔎 Theme search on top of botyaramatch (substring + fuzzy + layout)
├── botyaramatch/        # 📦 Vendored fuzzy-matching library (MIT)
├── auth.py              # 🔐 System user detection & PAM/su password check
├── settings.py          # 💾 Persistent settings (settings.json)
├── tui_utils.py         # 🧹 Terminal clearing & shared curses helpers
├── detector.py          # 🔍 .desktop scanner & X11/Wayland/PATH detection
├── history.py           # 📊 Atomic launch history & session sorting
├── launcher.py          # 🚀 Session launcher (greetd / startx / Wayland / TTY)
├── updater.py           # 🔄 git pull updater & automatic app restart
├── i18n.py              # 🌐 Interface localization (Русский / English)
├── ascii_art.py         # 🖼️ ASCII logo presets & custom banner generator
├── greetings.py         # 💬 100+ time-of-day greetings
├── config.py            # ⚙️ User, timeout, paths, and curses UI settings
├── fallback.sh          # 🛟 Emergency bash menu if Python fails
└── LICENSE              # 📄 MIT License
```

---

## 📦 Requirements

- 🐍 **Python 3.10+** (system Python with standard `curses` module — no `venv` or `pip` needed)
- 🤝 **`greetd`** *(recommended for the primary installation method — installed automatically by `greetd-install.sh` or via the per-distro guide below)*
- 🖼️ **For X11 sessions**: `startx` (`xorg-xinit` / `xinit`)
- 🪟 **For Wayland sessions**: your Wayland compositor (e.g. `hyprland`, `sway`, `river`, `labwc`, `wayfire`, `startplasma-wayland`, `gnome-session`)

---

## 📍 Where to Install (Recommended Paths)

Choose the installation path based on how you run `botyaradm`:

| Scenario | Recommended Path | Notes |
| --- | --- | --- |
| ⭐ **`greetd` (primary method, recommended)** | `/opt/botyaradm` *(state in `/var/lib/botyaradm`)* | Full display manager integration: clicking "Logout" in your DE brings you right back to `botyaradm` without the auto-select timer! |
| 👤 **TTY1 autologin (without `greetd`)** | `~/.config/botyaradm` | Lives inside your user config directory without `sudo`, started from `fish` / `bash` / `zsh`. |
| 👥 **Standalone `systemd` service (without `greetd`)** | `/opt/botyaradm` | Direct `/dev/tty1` launch via `botyaradm.service`. |

---

## 🐧 Installing `greetd` on Different Linux Distros

If `greetd` is not installed yet (`greetd-install.sh` can install it automatically, or you can install the package manually):

| Distribution | Install Command | Notes |
| --- | --- | --- |
| **Arch Linux / Manjaro / EndeavourOS / CachyOS / Garuda** | `sudo pacman -S greetd` | Available in official `extra` repo |
| **Debian (12+) / Ubuntu (23.04+) / Linux Mint / Pop!_OS** | `sudo apt update && sudo apt install greetd` | Default daemon user is `_greetd` (`greetd-install.sh` detects this automatically) |
| **Fedora** | `sudo dnf install greetd` | In official Fedora repositories |
| **openSUSE (Tumbleweed / Leap)** | `sudo zypper install greetd` | In standard repositories |
| **Void Linux** | `sudo xbps-install -S greetd` | `runit` service is in `/etc/sv/greetd` |
| **Alpine Linux** | `sudo apk add greetd` | In `community` repository (OpenRC) |
| **Gentoo** | `sudo emerge gui-libs/greetd` | Package `gui-libs/greetd` |
| **ALT Linux** | `sudo apt-get update && sudo apt-get install greetd` | Available in Sisyphus / p10+ |
| **NixOS** | `services.greetd.enable = true;` | Declared in `/etc/nixos/configuration.nix` |
| **From source (Cargo / Rust)** | `cargo install --locked greetd` | Fallback if not packaged ([greetd upstream](https://git.sr.ht/~kennylevinsen/greetd)) |

> 💡 To launch **X11** sessions (XFCE, i3, bspwm, Awesome, KDE X11, etc.), make sure `startx` is installed as well:
> - Arch: `sudo pacman -S xorg-xinit`
> - Debian / Ubuntu: `sudo apt install xinit`
> - Fedora: `sudo dnf install xorg-x11-xinit`
> - Void: `sudo xbps-install -S xinit`

---

## 🛑 How to Disable Existing Display Managers (`sddm`, `gdm`, `lightdm`, etc.)

Only **one** display manager should manage your graphical login VT at a time. Before enabling `greetd` (or `botyaradm.service`), disable any currently enabled DM (`greetd-install.sh` handles this automatically!).

### 1. Check which DM is currently enabled (systemd)

```bash
systemctl status display-manager.service
# or inspect the symlink target:
readlink -f /etc/systemd/system/display-manager.service
```

### 2. Disable the active DM

> ⚠️ **Tip:** Run `systemctl disable` **without** `--now` when running inside a live graphical session — otherwise your current desktop session will terminate immediately. Without `--now`, the change cleanly takes effect on next reboot!

```bash
# KDE (SDDM)
sudo systemctl disable sddm.service

# GNOME (GDM — named gdm on Arch/Fedora, gdm3 on Debian/Ubuntu)
sudo systemctl disable gdm.service
sudo systemctl disable gdm3.service

# XFCE / Cinnamon / MATE (LightDM)
sudo systemctl disable lightdm.service

# Other display managers (if installed)
sudo systemctl disable ly.service
sudo systemctl disable lxdm.service
sudo systemctl disable slim.service
sudo systemctl disable xdm.service
sudo systemctl disable cosmic-greeter.service
```

**On non-`systemd` init systems:**
- **OpenRC (Alpine / Gentoo / Artix):** `sudo rc-update del sddm default` *(replace `sddm` with `gdm` / `lightdm` / `display-manager`)*
- **runit (Void / Artix):** `sudo rm -f /var/service/sddm` *(or `/var/service/gdm`, `/var/service/lightdm`)*

---

## 🛠️ Installation & Setup Tutorial

### ⭐ Method 1 (Primary, Recommended): Via `greetd`

Why `greetd` is the best way to run `botyaradm`:
- **Return to `botyaradm` on DE Logout**: whenever you click **"Logout"** in KDE, GNOME, XFCE, Hyprland, Sway, i3, or any other DE/WM, the session exits cleanly and `greetd` **immediately brings you back to `botyaradm`**!
- **No Auto-Select Timeout After Logout**: `botyaradm` records when a session has been launched in the current kernel boot (`boot_id`). When returning to `botyaradm` after logging out of a DE, **the auto-launch countdown timer does NOT start** — `botyaradm` waits calmly so you can switch DEs, switch users, open Settings `[w]`, or power off `[p]`. *(If you also want the countdown disabled on initial boot, pass `--no-autostart` or set `Auto-launch timeout: Off` in `[w]` Settings.)*
- **Proper PAM Sessions**: full `pam_systemd`, `XDG_RUNTIME_DIR`, `PipeWire`, `Polkit`, audio, and seat permissions out of the box across Wayland, X11, and TTY.

#### Option 1A: One-Command Automated Setup with `greetd-install.sh` 🚀

The easiest way — the script checks Python and `greetd` (offering to install `greetd` for your distro if missing), disables any active DM (saving its name so `--uninstall` can restore it later), installs `botyaradm` to `/opt/botyaradm`, migrates your existing theme settings, creates the `botyaradm` CLI command, and enables `greetd`:

```bash
git clone https://github.com/dimasbotyara/botyaradm.git
cd botyaradm
chmod +x greetd-install.sh
./greetd-install.sh
```

Useful installer flags:
- `./greetd-install.sh --no-autostart` — disable the auto-launch countdown on initial system boot too;
- `./greetd-install.sh --vt 2` — use `tty2` instead of `tty1`;
- `./greetd-install.sh --uninstall` — uninstall `botyaradm` and optionally re-enable your previous DM.

Once finished, simply reboot (`reboot`)! ✨

#### Option 1B: Manual Step-by-Step `greetd` Setup 🔧

If you prefer configuring everything by hand:

1. **Install `greetd`** for your distro (see table above) and disable your previous DM (`sddm`/`gdm`/`lightdm`).
2. **Clone `botyaradm` into `/opt/botyaradm`** and create the unified config directory `/var/lib/botyaradm`:
   ```bash
   sudo git clone https://github.com/dimasbotyara/botyaradm.git /opt/botyaradm
   sudo chmod +x /opt/botyaradm/fallback.sh /opt/botyaradm/greetd-install.sh

   # On Debian/Ubuntu replace greeter with _greetd:
   sudo mkdir -p /var/lib/botyaradm
   sudo chown -R greeter:greeter /var/lib/botyaradm
   sudo chmod 0777 /var/lib/botyaradm
   ```
3. **Edit `/etc/greetd/config.toml`** (optionally back up first with `sudo cp /etc/greetd/config.toml /etc/greetd/config.toml.bak.botyaradm`):
   ```toml
   [terminal]
   vt = 1

   [default_session]
   command = "/usr/bin/python3 /opt/botyaradm/main.py --greetd"
   user = "greeter"
   ```
   > 💡 On Debian / Ubuntu / Mint set `user = "_greetd"`. Add `--no-autostart` to `command` if you also want the countdown disabled on initial boot.
4. **(Optional) Create the `/usr/local/bin/botyaradm` convenience command**:
   ```bash
   printf '#!/bin/sh\nexec /usr/bin/python3 /opt/botyaradm/main.py "$@"\n' | sudo tee /usr/local/bin/botyaradm >/dev/null
   sudo chmod +x /usr/local/bin/botyaradm
   ```
5. **(Required for the "Require password on login" setting) Install the PAM hook.** Without it `greetd` asks for a password even when the setting is off — the daemon itself asks. Add as the first line of `/etc/pam.d/greetd`:
   ```bash
   sudo cp -a /etc/pam.d/greetd /etc/pam.d/greetd.bak.botyaradm
   sudo sed -i '1i auth       sufficient pam_exec.so quiet /usr/bin/python3 /opt/botyaradm/pam_nopasswd.py' /etc/pam.d/greetd
   sudo groupadd -f botyaradm-nopasswd && sudo usermod -aG botyaradm-nopasswd "$USER"
   ```
   `botyaradm --doctor` shows whether the hook is installed (`pam_passwordless_hook`) and whether the group is empty (`pam_nopasswd_group`).
   The line above adds **only the current** user — add everybody else (including accounts created later) with `sudo usermod -aG botyaradm-nopasswd name`. Who gets in, how to remove somebody and what it changes is covered in "The `botyaradm-nopasswd` group" below.
6. **Enable the `greetd` service**:
   ```bash
   # systemd (Arch, Debian, Ubuntu, Fedora, openSUSE):
   sudo systemctl enable --force greetd.service

   # OpenRC (Alpine, Gentoo):
   sudo rc-update add greetd default

   # runit (Void Linux):
   sudo ln -s /etc/sv/greetd /var/service/greetd
   ```
7. **Reboot** — `botyaradm` will greet you on `tty1`!

---

### Method 2: TTY1 Autologin + Fish Shell *(Alternative without `greetd`)* 🐟

A lightweight single-user setup without `greetd`: `systemd` logs you into `tty1` automatically, and `fish` launches `botyaradm` on login.

1. Clone into your user config directory:
   ```bash
   git clone https://github.com/dimasbotyara/botyaradm.git ~/.config/botyaradm
   chmod +x ~/.config/botyaradm/fallback.sh
   ```
2. Enable `tty1` autologin in `systemd`:
   ```bash
   sudo systemctl edit getty@tty1
   ```
   Add (replacing `your_username` with your Linux username):
   ```ini
   [Service]
   ExecStart=
   ExecStart=-/sbin/agetty --autologin your_username --noclear %I $TERM
   ```
3. Add `botyaradm` to `~/.config/fish/config.fish`:
   ```fish
   if status is-login
       if test -z "$DISPLAY" -a -z "$WAYLAND_DISPLAY" -a "$XDG_VTNR" = "1"
           set -l BOTYARADM_DIR "$HOME/.config/botyaradm"
           set -l BOTYARADM_MAIN "$BOTYARADM_DIR/main.py"
           set -l BOTYARADM_FALLBACK "$BOTYARADM_DIR/fallback.sh"

           if command -q python3; and test -f "$BOTYARADM_MAIN"
               python3 "$BOTYARADM_MAIN"
               if test $status -ne 0; and test -f "$BOTYARADM_FALLBACK"
                   bash "$BOTYARADM_FALLBACK"
               end
           else if test -f "$BOTYARADM_FALLBACK"
               bash "$BOTYARADM_FALLBACK"
           else
               exec startx
           end
       end
   end
   ```

---

### Method 3: TTY1 Autologin + Bash / Zsh 🐚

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

### Method 4: Standalone `systemd` Service (Without `greetd` or Shell Autologin) ⚙️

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
3. Enable the service:
   ```bash
   sudo systemctl disable getty@tty1
   sudo systemctl enable botyaradm.service
   ```

---

### Method 5: Manual Launch from Any TTY 💻

You can always launch `botyaradm` manually whenever you're in a TTY:

```bash
python3 ~/.config/botyaradm/main.py
```

---

## 🚪 Logging out of a DE drops me to a bare `tty` — how to fix

Symptom: you click **"Logout"** in XFCE/KDE/GNOME, Xorg logs
`Server terminated successfully (0)`, and instead of the `botyaradm` login
screen you land on a plain text console with a `login:` prompt.

The logout itself is fine (exit code `0`). What breaks is the next step:
`greetd` must start the command from `[default_session]`
(`botyaradm --greetd`) again. If that command exits before creating a
session, `greetd` logs

```text
greetd: error: check_children: greeter exited without creating a session
```

and exits with an error. `systemd` then takes over: `Restart=always` starts
`greetd` again, but after **5 crashes within 10 seconds** the unit enters
`failed (start-limit-hit)` and is never restarted — the VT stays in text
mode and is claimed by a regular `getty`. That is what feels like "logout
kicked me to a tty".

### What botyaradm now does about it

1. **The login screen no longer dies.** In `greetd` mode every failure
   (missing `startx`, no permissions on `/var/lib/botyaradm`, Ctrl+C,
   cancelled setup wizard) prints the reason and **re-executes the greeter
   process itself** via `execv` — the PID and the `$GREETD_SOCK` socket are
   preserved, so `greetd` still sees the same greeter and its restart limit
   is never spent.
2. **A `greetd.service` drop-in without limits.**
   `greetd-install.sh` installs [`greetd-restart.conf`](greetd-restart.conf)
   as `/etc/systemd/system/greetd.service.d/restart.conf`:
   `StartLimitIntervalSec=0`, `Restart=always`, `RestartSec=2`. The login
   screen now comes back as many times as needed, not five.
3. **`getty` cannot claim the chosen VT.** The installer also writes
   `greetd.service.d/vt.conf` with `Conflicts=getty@ttyN.service` for the
   configured `vt = N` (the stock unit only conflicts with `getty@tty1`).
4. **You can see the greeter coming back.** After logging out of a DE the
   tty/journal shows
   `[botyaradm] Returned from session (tty1, boot 1a2b3c4d) — starting the login screen…`.
5. **The emergency `fallback.sh`** starts `startx` with `-- vtN -keeptty`,
   so Xorg does not drift to another VT and lose its controlling tty.

### If you are already stuck on a `tty`

```bash
# 1. Why the greeter did not start
journalctl -b -u greetd.service -n 50 --no-pager

# 2. "start-limit-hit" → reset the limit and restart
sudo systemctl reset-failed greetd
sudo systemctl restart greetd

# 3. Install the drop-ins from this repo (fixes the cause, not the symptom)
sudo /opt/botyaradm/greetd-install.sh
```

Common journal entries:

| Journal entry | What to do |
| --- | --- |
| `Failed to execute /opt/botyaradm/main.py` / `Permission denied` | `sudo chmod -R a+rX /opt/botyaradm` |
| `Import error: No module named 'curses'` | reinstall Python with the `curses` module |
| `x11_missing_startx` / `startx: command not found` | install `xorg-xinit` (`xinit`), see "Requirements" |
| `greeter exited without creating a session` + `start-limit-hit` | reinstall the drop-ins: `sudo /opt/botyaradm/greetd-install.sh` |

---

## 🔐 Password, `Esc`, and the "suddenly wrong password" mystery

Three symptoms that looked like bugs — all three are now fixed (or explained).

### 1. A password is requested even though "Require password on login" is off

**Cause.** In greetd mode the password is asked by the `greetd` daemon, not by
`botyaradm`: greetd always creates a PAM session and runs `pam_authenticate`
(`create_session` → `initiate(service, authenticate=true)`). `require_password`
was only checked *after* greetd reported `ready`, so it could not suppress the
form that greetd itself draws.

**Fix.** `greetd-install.sh` puts one line at the very top of the `auth` stack
in `/etc/pam.d/greetd`:

```text
auth  sufficient  pam_exec.so quiet /usr/bin/python3 /opt/botyaradm/pam_nopasswd.py
```

`pam_nopasswd.py` allows passwordless login only when all of these hold:

* `require_password` in `/var/lib/botyaradm/settings.json` is **explicitly**
  off (missing file/key or broken JSON → the password is requested as before);
* the user is a member of the `botyaradm-nopasswd` group (the installer fills it
  with regular users, `uid` 1000–59999 and a real shell);
* the user is not `root` and the call comes from the `greetd` service
  (for `sshd`, `sudo`, `login` it always returns "ask for the password").

The group is a security boundary, not decoration: `settings.json` is shared and
writable by regular users, so without the group anybody could switch the
password off and log in as `root` at the display manager.

`botyaradm --doctor` reports `pam_passwordless_hook` and `pam_nopasswd_group`;
re-running `sudo ./greetd-install.sh` is idempotent.

#### 👥 The `botyaradm-nopasswd` group: who is in it and how to manage it

`pam_nopasswd.py` does not trust the settings file alone — it also checks group
membership. So "log in without a password" takes **two conditions at once**:
the setting is off **and** the user is in the group.

| What | How |
| --- | --- |
| Who gets in automatically | the installer adds every regular user (`uid` 1000–59999 with a real shell, not `nologin`/`false`) |
| Add manually | `sudo usermod -aG botyaradm-nopasswd name` — takes effect on the next login (in a session already open: `newgrp botyaradm-nopasswd`) |
| Remove from the group | `sudo gpasswd -d name botyaradm-nopasswd` — that user has to type a password at the display manager again |
| Never allowed | `root` (hard-coded check, even if you add it by hand) and system accounts without a real shell |
| Does not affect | SSH, `sudo`, `su`, `login` — the hook only fires for the PAM service `greetd` |
| Inspect membership | `getent group botyaradm-nopasswd` or `botyaradm --doctor` (line `pam_nopasswd_group`) |
| Disable entirely | turn the "Ask for a password at login" setting on — then everyone types a password, group members included |
| Remove the group | turn the setting on **and** `sudo gpasswd -d name botyaradm-nopasswd` (or drop it: `sudo groupdel botyaradm-nopasswd`) |

Things worth knowing:

* **The group alone does not disable the password.** While "Ask for a password
  at login" is on, everybody is asked for a password no matter which groups they
  belong to. The group only *permits* passwordless login once the setting is off.
* **A disabled setting alone does not disable the password either.** If the user
  is not in the group (a typical case: an account created after installation),
  the password is still requested. One `usermod -aG` fixes it.
* **Users created after installation** do not land in the group automatically:
  either run `sudo ./greetd-install.sh` again (it adds every eligible account)
  or `sudo usermod -aG botyaradm-nopasswd name`.
* **Why a group and not just a setting.** `/var/lib/botyaradm/settings.json` is
  shared and writable by regular users (the same config serves greetd and the
  TTY launch). Without the group any local user could switch the password off
  and log in as `root` at the display manager. Group membership can only be
  changed by `root`, and `root` is never added to it.
* **If the group is empty** (or missing), *nobody* can log in without a
  password — even with the setting off: `pam_nopasswd.py` finds no membership
  and returns "ask for the password". `botyaradm --doctor` warns with
  `botyaradm-nopasswd: empty (nobody can log in without a password)`. This is a
  typical after-effect of `groupdel` or a manual `/etc/group` edit.
* **Setting on, but passwordless login still wanted** — not possible by design:
  `pam_nopasswd.py` returns "ask for the password" in that case. One setting,
  one behaviour.

### 2. `Esc` on the password screen returns to the same screen instead of a TTY

**Cause.** `Esc` used to cancel the PAM session and restart the login loop, so
greetd immediately asked for the password again.

**Fix.** `Esc` now really leaves for the console: it activates a free VT
(`VT_ACTIVATE`, `tty2…tty12`, skipping the one greetd/getty occupy), or starts a
plain login shell through greetd when the kernel forbids the switch
(`CAP_SYS_TTY_CONFIG` / controlling-tty rules in `vt_ioctl.c`), and otherwise
prints the exact reason (`tty_switch_blocked` / `tty_no_console`).

### 3. "Wrong password" — and SSH rejects the same password too

That is **not** an attempt-based lockout. The usual cause is an **expired
password or account** (`chage -d 0`, or `PASS_MAX_DAYS` elapsed):

| PAM step | `pam_unix` result | What the user sees |
| --- | --- | --- |
| `pam_authenticate` (correct password) | `PAM_SUCCESS` | — |
| `pam_acct_mgmt` | `PAM_NEW_AUTHTOK_REQD` (12) | "wrong password" in the DM; `You are required to change your password immediately` over SSH |

The password *is* correct, but no session is granted until it is changed — and
SSH cannot change it without a TTY ("Password change required but no TTY
available"). Verified against a real `sshd`.

`botyaradm` now distinguishes account states (`passwd -S` + shadow): `ok`,
`password_expired`, `account_expired`, `locked`, `no_password`, `unknown`,
explains the real reason on the login screen, and offers to change the password
right there (`F2`, `pam_chauthtok`). In greetd mode greetd itself changes an
expired password during the session (`worker.rs` calls `pam_chauthtok` on
`PAM_NEW_AUTHTOK_REQD`), so just answer its prompts: current → new → confirm.

Manual repair from a TTY or SSH:

```bash
passwd                 # change your own password — the account recovers
sudo chage -l user     # "Password expires", "Account expires"
sudo usermod -U user   # if the account is locked (`passwd -S user` shows L)
sudo faillock --user user --reset   # if pam_faillock locked it
```

---

## 🔤 A Good Cyrillic-Capable TTY Font (featuring Terminus)

`botyaradm` runs directly on the **Linux console** (`tty1`…`tty6`), so how good it looks depends entirely on the **kernel console font**. The default `VGA8x16` baked into the kernel is small and chunky, and it may not contain Cyrillic at all — instead of `Привет` you get `?????` or mojibake. On top of that, our TUI draws its boxes with `╭ ─ │ ╮` (U+2500…), and the font has to provide those glyphs.

The best choice for a TTY is **[Terminus](https://terminus-font.sourceforge.net/)** 🖋️: a bitmap font (pixel-perfect, no antialiasing — exactly what a console wants), monospaced, designed for 8+ hours of daily screen work, and it ships **Cyrillic** (Windows-1251, ISO-8859-5, KOI8-R/U, PT154) plus the **box-drawing** glyphs `┌─┐│└┘╭╮` that `botyaradm`'s UI is built on.

---

### 1. How to Read Terminus File Names 🏷️

| Part of the name | Meaning | Examples |
| --- | --- | --- |
| `ter-v16b` | "raw" upstream build: `ter-<charset><size><style>` | `ter-v16b`, `ter-v24b`, `ter-v32n` |
| `n` / `b` / `v` | normal / bold / "VGA-bold" (14 and 16 px only) | `ter-v16n` → `ter-v16b` |
| Number after the letter | glyph height in pixels: 12, 14, 16, 18, 20, 22, 24, 28, 32 | `16` for Full HD, `24`–`32` for HiDPI |
| Charset letter | `v` — "all in one" (~110 code pages **including Cyrillic**); the rest are narrow sets (`c` cp1251, `k` KOI8-R, `u` KOI8-U…). We need **`v`** | `ter-v16b` |
| `CyrSlav-Terminus16.psf.gz` | the **Debian/Ubuntu** variant (built by the `console-setup` package), charset `CyrSlav` | `CyrSlav-Terminus16.psf.gz` |

> 💡 Terminus glyph boxes are 8 px wide and n px tall (e.g. 8×16), so the "size" in the name is the `FONTSIZE` height in your console config. If lines no longer fit on screen, pick a smaller font: `ter-v14b` instead of `ter-v16b`.
>
> ✍️ All examples below use the **`b` (bold)** variant: the strokes are heavier and console text is noticeably easier to read, especially on light backgrounds and budget monitors. If you prefer thinner strokes, use the same size with the letter `n` (`ter-v16n`) — nothing else in the commands changes.

---

### 2. Where Console Fonts Live 📂

| Distribution | Font directory | Example file |
| --- | --- | --- |
| **Arch / Manjaro / EndeavourOS / CachyOS / Garuda / Void / Artix** | `/usr/share/kbd/consolefonts` | `ter-v16b.psfu.gz` |
| **Fedora / RHEL / Rocky / AlmaLinux** | `/usr/lib/kbd/consolefonts` | `ter-v16b.psfu.gz` |
| **openSUSE (Tumbleweed / Leap)** | `/usr/share/kbd/consolefonts` | `ter-v16b.psfu.gz` |
| **Debian / Ubuntu / Mint / Pop!_OS / Alpine / Gentoo** | `/usr/share/consolefonts` | `CyrSlav-Terminus16.psf.gz` |
| **ALT Linux** | `/lib/kbd/consolefonts` | `ter-v16b.psfu.gz` |

A catch-all search if the directory differs:

```bash
find /usr/share/kbd/consolefonts /usr/lib/kbd/consolefonts /usr/share/consolefonts \
     -iname '*ter*' -o -iname '*terminus*' 2>/dev/null | sort
```

---

### 3. Installing Terminus per Distro 📦

The console tools (`setfont`, `showconsolefont`) live in the **`kbd`** package — install it together with the font.

| Distribution | Install command |
| --- | --- |
| **Arch Linux / Manjaro / EndeavourOS / CachyOS / Garuda** | `sudo pacman -S terminus-font kbd` |
| **Debian 12+ / Ubuntu 22.04+ / Mint / Pop!_OS** | `sudo apt install kbd console-setup` — Terminus fonts already ship inside `console-setup-linux` (`CyrSlav-Terminus16.psf.gz`) |
| **Fedora / RHEL 9+ / Rocky / AlmaLinux** | `sudo dnf install terminus-fonts-console kbd` |
| **openSUSE (Tumbleweed / Leap)** | `sudo zypper install terminus-bitmap-fonts kbd` |
| **Void Linux** | `sudo xbps-install -S terminus-font kbd` |
| **Alpine Linux** | `sudo apk add font-terminus kbd` |
| **Gentoo** | `sudo emerge media-fonts/terminus-font sys-apps/kbd` |
| **ALT Linux** | `sudo apt-get update && sudo apt-get install fonts-console-terminus kbd` |
| **NixOS** | `console.packages = [ pkgs.terminus_font ];` + `console.font = "ter-v16b";` (see below) |
| **From source** | see the block below ⬇️ |

<details>
<summary>🛠️ Building Terminus from source (if your distro has no package)</summary>

```bash
wget https://sourceforge.net/projects/terminus-font/files/terminus-font-4.49.1/terminus-font-4.49.1.tar.gz
tar xf terminus-font-4.49.1.tar.gz && cd terminus-font-4.49.1

# set --psfdir to the directory for your distro from the table above
./configure --prefix=/usr --psfdir=/usr/share/kbd/consolefonts
make -j"$(nproc)"
sudo make install fontdir
```

You end up with `ter-v*.psfu.gz` files — these already embed the Unicode table (important for a UTF-8 console).
</details>

Verify the font landed and take a look at it:

```bash
# switch to a real console first: Ctrl+Alt+F2 (log in as your user)
find /usr/share/kbd/consolefonts /usr/lib/kbd/consolefonts /usr/share/consolefonts \
     -iname 'ter-*16*.psf*' -o -iname '*Terminus16*' 2>/dev/null
showconsolefont            # glyph table of the currently loaded font
```

---

### 4. Trying a Font "Right Now" 👀

⚠️ Every command in this section must be run on a **real TTY** (`Ctrl+Alt+F2`), not in a terminal inside X/Wayland — otherwise you get `Couldn't get a file descriptor referring to the console`.

```bash
# temporary (until reboot / until you reset it)
sudo setfont ter-v16b                  # Arch, Fedora, Void, ALT, openSUSE...
sudo setfont CyrSlav-Terminus16.psf.gz # Debian / Ubuntu / Alpine / Gentoo

# HiDPI (4K) — bigger
sudo setfont ter-v32n

# "double" the current font (glyphs up to 16×16 only — a quick size check)
sudo setfont -d

# back to the default font
sudo setfont

# show the glyph table of the current font again
showconsolefont
```

What it looks like in a Russian locale after `setfont ter-v16b`:

```text
╭──────────────────────────── botyaradm ────────────────────────────╮
│  Привет, бро!  Select a session:  [Wayland]  [X11]  [TTY]         │
│  → Hyprland                                                       │
╰───────────────────────────────────────────────────────────────────╯
```

If you see `?`, diamonds or garbage instead of the boxes or Cyrillic — jump to the [troubleshooting table](#-troubleshooting-font-not-applied-or-cyrillic-turned-into-garbage) at the end.

---

### 5. Making It Permanent via `/etc/vconsole.conf` (systemd) ⚙️

This is the "canonical" way for **Arch, Fedora, openSUSE, Void (systemd), ALT, NixOS**, and also for Debian/Ubuntu when you use `kbd` instead of `console-setup`.

`/etc/vconsole.conf` is read by **`systemd-vconsole-setup.service`** on every boot; it calls `loadkeys` for the keymap and `setfont` for the font, switches the console to **UTF-8** by itself, and picks up the Unicode table from `.psfu` files.

```ini
# /etc/vconsole.conf
KEYMAP=ru
FONT=ter-v16b
# FONT_MAP=                 # translation map for legacy 8-bit encodings — usually not needed
# FONT_UNIMAP=              # a custom Unicode map if the font has none built in
```

🔹 **How to specify `FONT`:**

- **short name** (`ter-v16b`) — `setfont` looks the file up in your distro's font directory (see table in section 2);
- **full path** (`/usr/share/kbd/consolefonts/ter-v16b.psfu.gz`) — the most reliable option and **required** when the font lives outside the standard directory or your distro can't find it.

🔹 **If your password contains Latin letters**, don't lock `KEYMAP=ru`: you'd be typing it blind. Either keep `KEYMAP=us` (switch layout inside the session) or add a toggle:

```ini
KEYMAP=us
KEYMAP_TOGGLE=ru
```

🔹 **Apply without rebooting:**

```bash
# re-reads /etc/vconsole.conf and applies font + keymap to all consoles
sudo systemctl restart systemd-vconsole-setup.service

# make sure the service is happy
systemctl status systemd-vconsole-setup.service
localectl status          # shows VC Keymap / X11 Layout
```

> ⚠️ On **Arch Linux**, `/etc/vconsole.conf` is often generated by `localectl` (`sudo localectl set-keymap ru`), which **rewrites the whole file**. Edit `vconsole.conf` by hand — or set everything through `localectl` so your `FONT` isn't lost.

🔹 **Early boot (Arch):** to get Terminus already in the initramfs (no small-text flash and no font "jump"), add the hook to `/etc/mkinitcpio.conf`:

```bash
# /etc/mkinitcpio.conf
HOOKS=(base udev autodetect keyboard keymap consolefont modconf block filesystems fsck)
```

and rebuild: `sudo mkinitcpio -P`. The initramfs font comes from the same `FONT=` in `vconsole.conf`.

🔹 **Kernel before userspace:** if Terminus is built into your kernel (some distros do this), enable it with the `fbcon=font:TER16x32` boot parameter (or `fbcon=font:VGA8x16` if the big font gets in the way).

---

### 6. Debian / Ubuntu: `console-setup` instead of `vconsole.conf` 🐧

On Debian and Ubuntu the `systemd-vconsole` component is **deliberately not enabled**: the console is configured by the **`console-setup`** package via `setupcon`. Creating `/etc/vconsole.conf` alone may be ignored (or only partially applied).

**Option A — the native way (recommended for Debian/Ubuntu/Mint/Pop!_OS):**

```bash
sudo apt install console-setup console-setup-linux kbd
sudo nano /etc/default/console-setup
```

```ini
# /etc/default/console-setup
ACTIVE_CONSOLES="/dev/tty[1-6]"
CHARMAP="UTF-8"
CODESET="CyrSlav"      # Cyrillic (Slavic); for "all in one" use Uni2 / Uni3 / FullCyrSlav
FONTFACE="Terminus"    # or TerminusBold for a bolder look
FONTSIZE="16"          # 14 | 16 | 18x10 | 20x10 | 22x11 | 24x12 | 28x14 | 32x16
```

```bash
sudo setupcon                  # apply immediately on the current console
sudo update-initramfs -u       # so the font also applies at the early boot stage
```

Or do the same interactively: `sudo dpkg-reconfigure console-setup` → *Encoding: UTF-8* → *Character set: Cyrillic — Slavic languages* → *Font: Terminus* → *Size*.

> 💡 `setupcon` caches a ready-to-load font with the Unicode table in `/etc/console-setup/cached_*.psf.gz`. You can load that file manually, too: `sudo setfont /etc/console-setup/cached_CyrSlav-Terminus16.psf.gz`.

**Option B — the `systemd` way (`/etc/vconsole.conf`):**

```bash
sudo apt install kbd
sudo tee /etc/vconsole.conf >/dev/null <<'EOF'
KEYMAP=us
FONT=/usr/share/consolefonts/CyrSlav-Terminus16.psf.gz
EOF

# keep console-setup from overwriting the font
sudo systemctl disable console-setup.service
sudo systemctl restart systemd-vconsole-setup.service
```

On Debian, use an **absolute path** to the font — the `systemd` service is much more reliable with a full path than with short names.

---

### 7. Non-systemd Distros: OpenRC, runit, NixOS 🧩

| System | Where to configure | Commands |
| --- | --- | --- |
| **OpenRC — Alpine** | `/etc/conf.d/consolefont` | `consolefont="ter-v16b.psf.gz"`, then `sudo rc-update add consolefont boot && sudo rc-service consolefont restart` |
| **OpenRC — Gentoo / Artix** | `/etc/conf.d/consolefont` | `consolefont="ter-v16b"`, then `sudo rc-update add consolefont boot && sudo rc-service consolefont restart` (for UTF-8: `unicode="YES"` in `/etc/rc.conf`) |
| **runit — Void Linux** | `/etc/rc.conf` | `FONT="ter-v16b"` (looked up in `/usr/share/kbd/consolefonts`), then `sudo reboot` |
| **NixOS** | `/etc/nixos/configuration.nix` | see below ⬇️ |

```nix
# /etc/nixos/configuration.nix
{
  console = {
    earlySetup = true;                                   # font from the very beginning of boot
    font = "ter-v16b";                                   # name inside the terminus_font package
    packages = [ pkgs.terminus_font ];                   # where the .psfu.gz comes from
    keyMap = "us";
  };
  # If the short name isn't picked up, use the full path:
  # font = "${pkgs.terminus_font}/share/consolefonts/ter-v16b.psf.gz";
}
```

```bash
sudo nixos-rebuild switch
systemctl status systemd-vconsole-setup   # should be active (exited) with no errors
```

---

### 8. Picking a Size for Your Monitor 📐

| Screen resolution | Diagonal class | Recommended font | Columns × rows (approx.) |
| --- | --- | --- | --- |
| 1366×768 / 1600×900 | 13–15" | `ter-v16b` | ~170×48 |
| 1920×1080 | 21–24" | `ter-v16b` / `ter-v18b` | ~240×67 |
| 1920×1080 | 15" laptop | `ter-v24n` (or `setfont -d`) | ~160×45 |
| 2560×1440 | 27" | `ter-v28n` | ~320×51 |
| 3840×2160 (4K) | 27"+ | `ter-v32n` | ~480×67 |

`botyaradm` is designed for classic **80×24** as well as big screens — boxes and the logo adapt. But if space is tight, set `SHOW_ASCII_LOGO = False` in `config.py` (or turn the logo off in Settings `w`): a large font plus the logo may not fit into 24 rows.

---

### 9. Final Checklist ✅

```bash
# 1. The font is installed and visible
ls /usr/share/kbd/consolefonts/ter-* /usr/share/consolefonts/*Terminus* 2>/dev/null | head

# 2. The console is in UTF-8 (otherwise Cyrillic and box drawing won't render)
localectl status | grep -i 'VC Keymap\|System Locale'
echo $LANG                            # expect ru_RU.UTF-8 or en_US.UTF-8
sudo kbd_mode -u                      # force UTF-8 console mode (kbd)

# 3. The font service is alive (systemd)
systemctl status systemd-vconsole-setup.service

# 4. After a reboot, confirm the font is the one you picked
showconsolefont
```

Don't forget the locale for the Russian interface (`botyaradm` uses it too):

```bash
# Debian / Ubuntu
sudo locale-gen ru_RU.UTF-8
# Arch / Fedora / openSUSE — uncomment ru_RU.UTF-8 in /etc/locale.gen, then run
sudo locale-gen
```

---

### 10. Troubleshooting: Font Not Applied or Cyrillic Turned into Garbage 🔧

| Symptom | Cause | Fix |
| --- | --- | --- |
| `setfont: failed to read font` / `No such file or directory` | wrong directory or name (Debian ≠ Arch) | `find /usr/share /usr/lib -name '*ter-*'`; try the full path |
| `Couldn't get a file descriptor referring to the console` | ran it from a terminal inside X/Wayland | switch to `Ctrl+Alt+F2` and retry |
| The font applied but is back to the old one after reboot | the setting was session-only | `FONT=` in `/etc/vconsole.conf`, `consolefont` in OpenRC, `FONT=` in `/etc/rc.conf`, etc. |
| `vconsole.conf` "does nothing" on Debian | the console is configured by `console-setup` | configure `/etc/default/console-setup` + `sudo setupcon` |
| `?????` / diamonds instead of Cyrillic | console isn't in UTF-8 **or** the font has no Unicode table | `sudo kbd_mode -u`; use `ter-v*.psfu.gz` (upstream) or `CODESET="CyrSlav"/"Uni*"` (Debian) |
| Cyrillic is fine but `╭─╮` boxes became `+ - |` | an 8-bit charset was picked (`ter-c*`, `ter-k*`) | use the **`v`** charset (`ter-v16b`): it includes box drawing U+2500… |
| Garbage bytes in the logo/greeting | locale isn't UTF-8 | `LANG=ru_RU.UTF-8`, `locale-gen`, `localectl set-locale` |
| The font works but is too small | high-resolution screen | `setfont -d`, or `ter-v24n`…`ter-v32n` |
| `FONT` disappeared after `localectl set-keymap` | `localectl` rewrote `vconsole.conf` | put the `FONT=` line back (or manage the font along with `localectl` and `mkinitcpio`) |
| Bottom lines get cut off | font too large for this resolution | use a smaller size (`ter-v14b`) or disable the ASCII logo in Settings |

---

## 🗑️ Uninstalling `botyaradm` (`--uninstall`)

You can completely uninstall `botyaradm` anytime (both from a graphical terminal inside your DE and from a raw TTY) using `--uninstall`:

```bash
# If installed via greetd-install.sh:
botyaradm --uninstall
# or:
python3 /opt/botyaradm/main.py --uninstall

# If installed in your home config directory:
python3 ~/.config/botyaradm/main.py --uninstall
```

What `--uninstall` does:
1. **Detects all installation methods automatically**:
   - `greetd` integration (restores `/etc/greetd/config.toml` backup, removes Polkit rule, disables `greetd` service);
   - standalone `/etc/systemd/system/botyaradm.service`;
   - `getty@tty1` autologin override (`/etc/systemd/system/getty@tty1.service.d/*.conf` — asks whether to remove it);
   - shell autostart blocks in `~/.config/fish/config.fish`, `~/.bash_profile`, `~/.zprofile`, etc. (strips only the `botyaradm` block and keeps a `.bak.botyaradm` backup) plus `~/.xinitrc.botyaradm`;
   - `/usr/local/bin/botyaradm` CLI wrapper.
2. **Checks which Display Managers are installed on your system** (`sddm`, `gdm` / `gdm3`, `lightdm`, `ly`, `lxdm`, `slim`, `xdm`, `cosmic-greeter`, etc.):
   - lists every installed DM found (highlighting the one you had active before installing `botyaradm`);
   - lets you enter any custom DM service name manually (verifying that its binary/service is actually installed);
   - or choose **"Do not enable any DM (keep plain TTY login)"**!
3. **Removes `botyaradm` folders** (`/opt/botyaradm`, `~/.config/botyaradm`, `/var/lib/botyaradm`, and the app directory).

---

## ⌨️ Controls & CLI Options

### TUI Controls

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
| `Esc` (on the password screen) | Switch to a real `tty` (in greetd mode) or exit |
| `F2` (on the password screen) | Change the password if it is expired |
| `q` / `Esc` / `Ctrl+C` | Exit / cancel |

### Command-Line Options (`main.py`)

| Option | Description |
| --- | --- |
| `-h`, `--help` | Show help in the configured language (or `-l ru`/`-l en`) |
| `-v`, `--version` | Print the application version identifier (option case is ignored) |
| `-m`, `--minimal` | Colored minimal inline DE/WM selector & real session launcher (no curses) |
| `-s`, `--settings` | Open settings (combined with `-m` / `-ms`: colored minimal inline settings menu) |
| `-c`, `--config` | Pick an installed terminal editor and open the active `settings.json` |
| `-g`, `--greetd` | Run as a greeter for the `greetd` daemon (uses `$GREETD_SOCK`) |
| `-w`, `--setup`, `--wizard` | Force-open the initial Setup Wizard |
| `-e`, `--launch SESSION` | Directly launch a DE/WM by name, command, or fuzzy match (`--session`) |
| `--power ACTION` | Run a CLI power action: `reboot`, `poweroff`, or `suspend` |
| `-t`, `--theme SPEC` | Override color theme for this run (ID, name, `random`, `random_dark`, etc.) |
| `-l`, `--lang CODE` | Override interface language for this run (`ru` \| `en`) |
| `-u`, `--user NAME` | Select a user; `--user=NAME` is also accepted |
| `-n`, `--no-autostart` | Disable the auto-launch countdown timer for this invocation |
| `--timeout SEC` | Override auto-launch timeout for this invocation (`0..300`) |
| `--password`, `--no-password` | Override password prompting for this invocation only |
| `--logo STYLE`, `--no-logo` | Override ASCII logo style (`classic`, `block`, `cat`...) or hide it |
| `--pointer=SYM` | Override selection pointer symbol (`>>`, `>`, `->`, ...) |
| `--border-style STYLE` | Override menu border style (`classic`, `rounded`, `single`, `double`, `heavy`, `dashed`, `blocks`, `ascii_double`, `minimal_line`) |
| `--no-borders`, `--no-hints`, `--no-status-bar`, `--no-greeting`, `--no-clear` | Disable borders, hints, status bar, greeting, or terminal clearing |
| `--12h` / `--24h` | Override clock format for this run |
| `--color`, `--no-color` | Force or disable ANSI colors (`--monochrome`) |
| `-d`, `--dry-run` | Simulate session launch / power / config changes without executing |
| `--status`, `--doctor`, `--check` | Show status summary, full system diagnostics, or curses/TTY check |
| `--list-sessions`, `--list-themes`, `--list-users`, `--list-ascii` | Colored lists of sessions, themes (with swatches), users, and ASCII styles |
| `--preview-logo [STYLE]` | Print the current or specified ASCII logo in the active theme colors |
| `--history`, `--clear-history` | Show or clear launch history (`history.json`) |
| `--config-path`, `--show-config` | Print active config paths or current `settings.json` |
| `--get KEY`, `--set KEY=VALUE`, `--reset` | Read, update & save settings (repeatable), or reset to defaults |
| `--export-config FILE`, `--import-config FILE` | Export or import `settings.json` (`-` supported for stdin/stdout) |
| `--update` | Check for and install updates via `git pull --ff-only` |
| `-j`, `--json`, `-y`, `--yes` | Machine-readable JSON output for info commands, and auto-confirm prompts |
| `--uninstall` | Interactive full uninstaller & Display Manager restorer |

Options can be combined: `botyaradm -m -s` (or `-ms`) opens the colored minimal interactive settings menu inline, `botyaradm -m -t tokyo_night` opens the colored minimal DE/WM launcher in Tokyo Night, and `botyaradm --set theme=nord language=en` updates and saves settings in one command. **Option names** are case-insensitive (`-V` equals `-v`); values such as usernames remain case-sensitive. Unknown options print an error and the help text.

---

## 🕐 Time-of-Day Theme Schedule

botyaradm can automatically switch the color theme depending on the hour of day.

1. In the main menu press `w` to open **Settings**.
2. Select **"Time-of-day themes (schedule)"** and press `Enter`.
3. In the schedule menu:
   - the first row is the **"Enable theme schedule"** toggle (`Enter` or `Space` — on/off);
   - then 24 hour rows: `00:00`, `01:00`, … `23:00` (in 12h mode — `12:00 AM`, `01:00 AM`, … `11:00 PM`);
   - press `Enter` on any hour to choose the theme for that hour;
   - **"Schedule presets"** — apply ready-made schedules in one click;
   - the last row clears all hours.
4. The theme picker offers:
   - **"No change"** — keep the previous hour's theme (the default);
   - **"App's configured theme"** — revert to the app's configured base theme;
   - **random modes**: "Random theme", "Random (light only)", "Random (dark only)";
   - **random family themes**: "Random: Catppuccin", "Random light: Gruvbox", "Random dark: Ayu", etc.;
   - any of the visible (non-hidden) concrete themes.

Every choice has a live color preview as you scroll with the arrow keys.

Notes:
- **"No change" inherits cyclically**: an unassigned hour takes the theme of the nearest previous assigned hour (wrapping past midnight: `0 → 23 → 22 → …`). For example, set `08:00 = Catppuccin Latte` and `20:00 = Catppuccin Mocha` and you get light Latte from 08:00 to 19:00 and dark Mocha from 20:00 to 07:00. If no hour is assigned at all, the base theme from Settings is used.
- An inherited hour shows exactly the same theme as its source: a random theme is resolved against the assigned hour, so "No change" does not re-roll a new random theme.
- A random theme is chosen deterministically from a "date + hour" seed, so it stays stable within the hour (the menu does not flicker between themes) and changes with each new hour or day.
- The base theme can also be random — all random modes are available in its picker, just like in the schedule.
- The schedule applies live: leave the main menu open and the interface recolors automatically when an assigned hour begins.
- Schedule settings are stored in `settings.json` (`theme_schedule_enabled` and `theme_schedule`).
- **Settings show both themes at once**: the **"Color theme"** row displays the app theme plus the theme currently supplied by the schedule, e.g. `Gruvbox Dark (Tokyo Night Storm)`. The part in parentheses is the time-of-day theme; there are no parentheses when the schedule is off, when the current hour is set to "App's configured theme", or when both names match. Random modes are shown as the theme that was actually rolled.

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

- `BOTYARADM_DIR` — automatically uses the unified `/var/lib/botyaradm` directory when present (shared by both `greetd` and manual `botyaradm` launches from TTY), or `~/.config/botyaradm` for user-local installs (can also be overridden via `BOTYARADM_CONFIG_DIR`).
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
