<p align="center">
  <img src="assets/banner-ru.svg" alt="Баннер botyaradm" width="100%"/>
</p>

<p align="center">
  <a href="README.md">🇬🇧 English</a> | <strong>🇷🇺 Русский</strong>
</p>

---

# 🖥️ botyaradm

**botyaradm** — лёгкий, быстрый и уютный **TTY дисплей-менеджер / лаунчер сессий** для Linux на чистом Python с использованием встроенной библиотеки `curses`.

Работает напрямую на **системном Python** и не требует **ни одной внешней зависимости** — никаких `venv`, `pyenv`, `pip install` и поломок при обновлении Python или системы! 🚀

---

## ✨ Возможности

- 🤝 **Полноценная поддержка `greetd` (основной способ установки)** — нативная реализация IPC-протокола `greetd` (`$GREETD_SOCK`) на чистом стандартном Python (`socket`, `struct`, `json`). В комплекте идёт готовый скрипт автоустановки [`greetd-install.sh`](greetd-install.sh)!
- 🔁 **Умный возврат из DE/WM без автовыбора по таймеру** — при нажатии кнопки **«Выход» (Logout)** в вашей DE/WM демон `greetd` автоматически возвращает вас обратно в меню `botyaradm`, а сам `botyaradm` определяет, что сессия в этой загрузке уже запускалась, и **отключает таймер автозапуска**, чтобы вас не закинуло обратно в ту же DE через 5 секунд!
- 🗑️ **Удобное удаление одной командой (`--uninstall`)** — флаг `--uninstall` находит и аккуратно убирает все следы любого способа установки (`greetd`, `systemd`-сервис, `getty@tty1`, конфиги `fish`/`bash`/`zsh`, папки `/opt/botyaradm`, `~/.config/botyaradm`, `/var/lib/botyaradm`), **проверяет, какие дисплей-менеджеры реально установлены в системе** (`sddm`, `gdm`, `lightdm`, `ly`, `lxdm` и др.), и предлагает включить любой из них обратно — либо оставить чистый вход через TTY!
- 🧱 **Ноль сторонних зависимостей** — только стандартная библиотека Python (`curses`, `json`, `socket`, `struct`, `pathlib`, `configparser`, `shutil`, `pwd`). Библиотека поиска [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) встроена прямо в репозиторий (vendored, MIT) и сама не требует зависимостей — ничего устанавливать через `pip` не нужно.
- 🎨 **Стильный ASCII TUI на `curses` и 39 тем оформления** — аккуратные ASCII-рамки, логотип, теги типа сессии (`[X11]`, `[Wayland]`, `[TTY]`), часы и адаптивная вёрстка для больших терминалов и классического Linux TTY 80×24. Встроены 39 тем (**Ayu Dark/Mirage/Light**, **Gruvbox Dark/Material/Light/Dark Hard**, **Pacman (Arch Linux)**, **Catppuccin Mocha/Macchiato/Frappé/Latte**, **Dracula**, **Nord**, **Tokyo Night/Storm**, **One Dark/Light**, **Monokai Pro**, **Solarized Dark/Light**, **Everforest**, **Kanagawa/Dragon**, **Rosé Pine/Dawn**, **Synthwave '84**, **Cyberpunk**, **Matrix**, **Oxocarbon**, **Amber CRT**, **GitHub Dark**, **Night Owl**, **Palenight**, **Horizon**, **Nightfox**, **Modus Operandi**, **Monochrome**) с поддержкой 256 цветов и fallback на 8 цветов!
- 🧙 **Мастер настройки при первом запуске (Setup Wizard)** — открывается автоматически при старте (или по флагу `--setup`):
  - **Выбор пользователя**: если в системе больше одного пользователя, спрашивает, выбирать ли его при каждом входе или использовать одного по умолчанию (если пользователь один — выбирается автоматически).
  - **Запрос пароля**: поддержка системной PAM-авторизации через `greetd` IPC, `libpam` и `su`.
  - **Живой предпросмотр тем**: переключение всех 39 тем в реальном времени прямо при прокрутке.
- 🌐 **Смена языка интерфейса (Русский / English)** — переключение языка прямо в меню настроек (`←/→` или `Enter`) и на первом шаге мастера настройки; мгновенно переводит все меню, описания тем, стили ASCII-арта и приветствия по времени суток.
- ⚙️ **Полноценное меню настроек (`w`)** — клавиша `w` в главном меню открывает список всех настроек (тема, расписание тем, скрытие тем, язык интерфейса, стиль ASCII-логотипа, отображение интерфейса, опрос пользователя, пароль и др.) без шагов мастера — изменения применяются и сохраняются мгновенно. Поддерживается быстрый нечёткий поиск по настройкам (`/`).
- 🕐 **Переключение тем по времени во всех меню** — отдельное меню с расписанием на 24 часа (`00:00`…`23:00`, а в 12ч режиме — `12:00 AM`…`11:00 PM`) и готовыми пресетами расписания. На каждом часе можно выбрать **«Без изменений»**, **«Установленная тема в приложении»**, случайный режим или любую из 39 тем с живым предпросмотром. Расписание работает во **всех** меню (главное меню, настройки, расписание, выбор пользователя, ввод пароля, меню питания, мастер настройки) и перекрашивает интерфейс на лету при наступлении нового часа.
- 🙈 **Скрытие тем** — отдельная настройка **«Скрывать темы»** с мультивыбором: можно скрыть сразу все светлые или все тёмные темы, скрыть случайные режимы, целые семейства (или их светлые/тёмные варианты), а также отдельные темы (с поиском `/`). Скрытые темы исчезают из всех списков выбора и не выпадают в случайных режимах.
- 🎲 **Случайные темы** — режимы «Случайная», «Случайная (только светлые)», «Случайная (только тёмные)», а также случайная тема семейства (**Ayu**, **Gruvbox**, **Catppuccin**, **Tokyo Night**, **One**, **Solarized**, **Kanagawa**, **Rosé Pine**) — отдельно светлая или тёмная. Доступны и в выборе основной темы оформления, и в расписании по часам. Случайная тема стабильна в течение часа, меняется с новым часом/днём и учитывает скрытые темы.
- 🔎 **Поиск по темам и настройкам** — в любом выборе темы, в «Скрывать темы» и в меню настроек нажмите `/` и начните вводить запрос: список фильтруется прямо по мере набора. Поиск работает на встроенной библиотеке [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) (нечёткое сравнение + нормализация ё/е + **исправление раскладки**: `тщкв` → `nord`, `gruvboks` → Gruvbox). `Enter` — выбрать, `Esc` — отменить поиск.
- ⏻ **Меню управления питанием (`p`)** — перезагрузка, выключение компьютера и спящий режим прямо из главного меню с подтверждением действия.
- 🖼️ **Коллекция ASCII-логотипов** — встроенные стили (`classic`, `block`, `slant`, `mini`, `cyber`, `linux`, `cat`, `arch`) + генератор из своего текста (до 12 символов, латиница и кириллица).
- 🔄 **Автоперезапуск после обновления** — проверка обновлений через `git pull` в меню настроек: если обновление реально изменило файлы, botyaradm автоматически перезапускается и применяет новый код без ручных действий.
- 🕰️ **Честный 12ч режим** — часы с корректным суффиксом `AM`/`PM` в любой локали (раньше в русской локали `ru_RU.UTF-8` суффикс пропадал из-за особенности `strftime("%p")`).
- 🧹 **Автоматическая очистка терминала до и после работы** — всегда очищает экран перед запуском TUI и после выхода или старта сессии.
- 🔍 **Автопоиск DE/WM** — сканирует `/usr/share/xsessions/*.desktop`, `/usr/share/wayland-sessions/*.desktop`, а также проверяет 35+ известных команд из `KNOWN_SESSIONS` в `PATH`.
- ⚡ **Умная история и сортировка** — атомарно сохраняет счётчик запусков и время последнего использования в `history.json`, поднимая частые и недавние сессии наверх списка.
- ⏱️ **Живой таймер автозапуска** — при первом старте ПК запускает последнюю использованную DE/WM после настраиваемой паузы (по умолчанию `5` секунд) с ASCII-прогресс-баром (`[########..]`); отменяется любой клавишей и **автоматически отключается при возврате после выхода («Выход») из DE**.
- 💬 **100+ приветствий по времени суток** — неповторяющиеся случайные фразы для ночи, раннего утра, утра, дня, вечера и позднего вечера.
- 🚀 **Поддержка X11, Wayland и TTY**:
  - **X11**: создаёт `~/.xinitrc.botyaradm` (подгружая `~/.Xresources` и `~/.xprofile`, не трогая ваш `~/.xinitrc`) и передаёт управление через `startx`.
  - **Wayland**: выставляет `XDG_SESSION_TYPE=wayland` и запускает композитор с чистым login-окружением.
  - **TTY**: запускает интерактивную оболочку пользователя (в режиме `greetd`) или аккуратно возвращает управление в shell.
- 🛡️ **Аварийный Bash-режим** — в комплекте есть [`fallback.sh`](fallback.sh) без зависимости от Python на случай сбоя.

---

## 📁 Структура проекта

```text
botyaradm/
├── assets/
│   ├── banner-en.svg    # 🎨 Английский баннер для README
│   └── banner-ru.svg    # 🎨 Русский баннер для README
├── main.py              # 🚪 Точка входа, CLI-флаги, сценарий авторизации и запуска
├── greetd_ipc.py        # 🤝 Протокол IPC greetd ($GREETD_SOCK) и детектор выхода из DE
├── greetd-install.sh    # 🛠️ Автоматический установщик и настройщик greetd + botyaradm
├── greetd-restart.conf  # 🛟 systemd drop-in: экран входа перезапускается без лимита
├── uninstaller.py       # 🗑️ Удаление приложения (--uninstall) и возврат прежнего DM
├── menu.py              # 🖥️ Интерактивный curses TUI (сессии, выбор юзера, пароль)
├── setup_wizard.py      # 🧙 Мастер настройки с живым предпросмотром тем
├── settings_menu.py     # ⚙️ Меню настроек (клавиша `w`), мгновенное применение и сохранение
├── themes.py            # 🎨 39 цветовых тем (256 цветов + 8-цветный TTY fallback)
├── fuzzy_search.py      # 🔎 Поиск по темам поверх botyaramatch (подстрока + fuzzy + раскладка)
├── botyaramatch/        # 📦 Встроенная (vendored) библиотека нечёткого поиска, MIT
├── auth.py              # 🔐 Поиск пользователей системы и проверка пароля (PAM/su)
├── settings.py          # 💾 Сохранение настроек (settings.json)
├── tui_utils.py         # 🧹 Очистка терминала и общие утилиты curses
├── detector.py          # 🔍 Поиск .desktop файлов и бинарников в PATH
├── history.py           # 📊 Атомарная история запусков и сортировка
├── launcher.py          # 🚀 Запуск сессий (greetd / startx / Wayland / TTY)
├── updater.py           # 🔄 Обновление через git pull и автоперезапуск
├── i18n.py              # 🌐 Локализация интерфейса (Русский / English)
├── ascii_art.py         # 🖼️ Пресеты и генератор ASCII-логотипов
├── greetings.py         # 💬 100+ приветствий по времени суток
├── config.py            # ⚙️ Настройки пользователя, таймаута, путей и TUI
├── fallback.sh          # 🛟 Аварийное bash-меню при ошибке Python
└── LICENSE              # 📄 Лицензия MIT
```

---

## 📦 Требования

- 🐍 **Python 3.10+** (системный Python со стандартным модулем `curses` — без `venv` и `pip`)
- 🤝 **`greetd`** *(рекомендуется для основного способа установки — устанавливается автоматически скриптом `greetd-install.sh` или по туториалу ниже)*
- 🖼️ **Для X11-сессий**: `startx` (`xorg-xinit` / `xinit`)
- 🪟 **Для Wayland-сессий**: установленный Wayland-композитор (например, `hyprland`, `sway`, `river`, `labwc`, `wayfire`, `startplasma-wayland`, `gnome-session`)

---

## 📍 Куда рекомендовано устанавливать

Выбор пути зависит от способа запуска `botyaradm`:

| Сценарий | Рекомендуемый путь | Почему так удобнее |
| --- | --- | --- |
| ⭐ **`greetd` (основной способ, рекомендуется)** | `/opt/botyaradm` *(настройки в `/var/lib/botyaradm`)* | Полноценный дисплей-менеджер: при нажатии «Выход» (Logout) в DE вас возвращает обратно в `botyaradm` без таймера автозапуска! |
| 👤 **Autologin на `tty1` (без `greetd`)** | `~/.config/botyaradm` | Хранится в домашней папке без `sudo`, запускается из `fish` / `bash` / `zsh`. |
| 👥 **Автономный `systemd`-сервис (без `greetd`)** | `/opt/botyaradm` | Прямой запуск на `/dev/tty1` через `botyaradm.service`. |

---

## 🐧 Как установить `greetd` на разные дистрибутивы

Если демон `greetd` ещё не установлен в вашей системе (скрипт `greetd-install.sh` умеет ставить его сам, но вы также можете установить пакет вручную):

| Дистрибутив | Команда установки `greetd` | Примечание |
| --- | --- | --- |
| **Arch Linux / Manjaro / EndeavourOS / CachyOS / Garuda** | `sudo pacman -S greetd` | Доступен в официальном репозитории `extra` |
| **Debian (12+) / Ubuntu (23.04+) / Linux Mint / Pop!_OS** | `sudo apt update && sudo apt install greetd` | Системный юзер пакета называется `_greetd` (скрипт учитывает это автоматически) |
| **Fedora** | `sudo dnf install greetd` | В официальных репозиториях Fedora |
| **openSUSE (Tumbleweed / Leap)** | `sudo zypper install greetd` | В стандартном репозитории |
| **Void Linux** | `sudo xbps-install -S greetd` | Сервис `runit` лежит в `/etc/sv/greetd` |
| **Alpine Linux** | `sudo apk add greetd` | В репозитории `community` (OpenRC) |
| **Gentoo** | `sudo emerge gui-libs/greetd` | Пакет `gui-libs/greetd` |
| **ALT Linux** | `sudo apt-get update && sudo apt-get install greetd` | В репозитории Sisyphus / p10+ |
| **NixOS** | `services.greetd.enable = true;` | Прописывается в `/etc/nixos/configuration.nix` |
| **Сборка из исходников (Cargo / Rust)** | `cargo install --locked greetd` | Если пакета нет в вашем дистрибутиве ([исходники greetd](https://git.sr.ht/~kennylevinsen/greetd)) |

> 💡 Для запуска **X11**-окружений (XFCE, i3, bspwm, Awesome, KDE X11 и др.) убедитесь, что также установлен `startx`:
> - Arch: `sudo pacman -S xorg-xinit`
> - Debian / Ubuntu: `sudo apt install xinit`
> - Fedora: `sudo dnf install xorg-x11-xinit`
> - Void: `sudo xbps-install -S xinit`

---

## 🛑 Как отключить существующие дисплей-менеджеры (`sddm`, `gdm`, `lightdm` и др.)

В Linux на одном виртуальном терминале должен быть активен **только один** дисплей-менеджер. Перед включением `greetd` (или автономного сервиса `botyaradm`) нужно отключить текущий DM (если вы используете `greetd-install.sh`, скрипт сделает это за вас автоматически!).

### 1. Узнать, какой DM сейчас включён (systemd)

```bash
systemctl status display-manager.service
# или посмотреть, куда ведёт симлинк:
readlink -f /etc/systemd/system/display-manager.service
```

### 2. Отключить активный DM

> ⚠️ **Совет:** выполняйте `systemctl disable` **без** флага `--now`, если вводите команду внутри открытой графической сессии — иначе текущий рабочий стол закроется прямо сейчас. Без `--now` старый DM спокойно доработает до перезагрузки!

```bash
# KDE (SDDM)
sudo systemctl disable sddm.service

# GNOME (GDM — на Arch/Fedora называется gdm, на Debian/Ubuntu — gdm3)
sudo systemctl disable gdm.service
sudo systemctl disable gdm3.service

# XFCE / Cinnamon / MATE (LightDM)
sudo systemctl disable lightdm.service

# Другие популярные DM (если установлены)
sudo systemctl disable ly.service
sudo systemctl disable lxdm.service
sudo systemctl disable slim.service
sudo systemctl disable xdm.service
sudo systemctl disable cosmic-greeter.service
```

**Для систем без `systemd`:**
- **OpenRC (Alpine / Gentoo / Artix):** `sudo rc-update del sddm default` *(замените `sddm` на `gdm` / `lightdm` / `display-manager`)*
- **runit (Void / Artix):** `sudo rm -f /var/service/sddm` *(или `/var/service/gdm`, `/var/service/lightdm`)*

---

## 🛠️ Установка и автозапуск

### ⭐ Способ 1 (Основной, рекомендуется): Через `greetd`

Почему `greetd` — лучший вариант для `botyaradm`:
- **Возврат по кнопке «Выход» (Logout) в DE**: когда вы нажимаете **«Выход» / Logout** в KDE, GNOME, XFCE, Hyprland, Sway, i3 или любой другой DE/WM, сессия аккуратно завершается и `greetd` **сразу возвращает вас обратно в меню `botyaradm`**!
- **Без автовыбора с таймаутом после выхода**: `botyaradm` запоминает факт запуска сессии в текущей загрузке ядра (`boot_id`). Поэтому при возврате в меню после нажатия «Выход» в DE **обратный отсчёт автозапуска НЕ включается** — `botyaradm` спокойно ждёт, пока вы выберете другое окружение, смените пользователя, откроете настройки `[w]` или выключите ПК `[p]`. *(При желании отключить таймер даже при самом первом включении ПК можно флагом `--no-autostart` или выбрав `Таймаут автозапуска: Выкл` в настройках `[w]`.)*
- **Настоящие PAM-сессии**: корректно поднимаются `XDG_RUNTIME_DIR`, `pam_systemd`, `PipeWire`, `Polkit`, звук и права доступа к устройствам как для Wayland, так и для X11 и TTY.

#### Вариант 1А: Быстрая автоматическая установка через `greetd-install.sh` 🚀

Самый простой способ — скрипт сам проверит Python и `greetd` (при необходимости предложит установить `greetd` под ваш дистрибутив), отключит старый DM (сохранив его название для будущего возврата через `--uninstall`), скопирует проект в `/opt/botyaradm`, перенесёт ваши настройки тем, создаст команду `botyaradm` и включит `greetd`:

```bash
git clone https://github.com/dimasbotyara/botyaradm.git
cd botyaradm
chmod +x greetd-install.sh
./greetd-install.sh
```

Дополнительные параметры скрипта:
- `./greetd-install.sh --no-autostart` — отключить таймер автовыбора даже при первой загрузке системы;
- `./greetd-install.sh --vt 2` — использовать `tty2` вместо `tty1`;
- `./greetd-install.sh --uninstall` — полностью удалить `botyaradm` и при желании вернуть старый DM.

После завершения просто перезагрузите компьютер (`reboot`)! ✨

#### Вариант 1Б: Ручная настройка `greetd` шаг за шагом 🔧

Если вы предпочитаете настраивать всё вручную:

1. **Установите пакет `greetd`** под ваш дистрибутив (см. таблицу выше) и отключите старый DM (`sddm`/`gdm`/`lightdm`).
2. **Склонируйте `botyaradm` в `/opt/botyaradm`** и создайте единую директорию конфигов `/var/lib/botyaradm`:
   ```bash
   sudo git clone https://github.com/dimasbotyara/botyaradm.git /opt/botyaradm
   sudo chmod +x /opt/botyaradm/fallback.sh /opt/botyaradm/greetd-install.sh

   # На Debian/Ubuntu замените greeter на _greetd:
   sudo mkdir -p /var/lib/botyaradm
   sudo chown -R greeter:greeter /var/lib/botyaradm
   sudo chmod 0777 /var/lib/botyaradm
   ```
3. **Отредактируйте `/etc/greetd/config.toml`** (предварительно можно сохранить копию `sudo cp /etc/greetd/config.toml /etc/greetd/config.toml.bak.botyaradm`):
   ```toml
   [terminal]
   vt = 1

   [default_session]
   command = "/usr/bin/python3 /opt/botyaradm/main.py --greetd"
   user = "greeter"
   ```
   > 💡 На Debian / Ubuntu / Mint укажите `user = "_greetd"`. Если хотите отключить таймер автовыбора даже при первом включении компьютера, добавьте `--no-autostart` в конец `command`.
4. **(Опционально) Создайте удобную команду `botyaradm` в `/usr/local/bin/botyaradm`**:
   ```bash
   printf '#!/bin/sh\nexec /usr/bin/python3 /opt/botyaradm/main.py "$@"\n' | sudo tee /usr/local/bin/botyaradm >/dev/null
   sudo chmod +x /usr/local/bin/botyaradm
   ```
5. **Включите сервис `greetd`**:
   ```bash
   # systemd (Arch, Debian, Ubuntu, Fedora, openSUSE):
   sudo systemctl enable --force greetd.service

   # OpenRC (Alpine, Gentoo):
   sudo rc-update add greetd default

   # runit (Void Linux):
   sudo ln -s /etc/sv/greetd /var/service/greetd
   ```
6. **Перезагрузите компьютер** — на `tty1` вас встретит `botyaradm`!

---

### Способ 2: Autologin на `tty1` + Fish *(альтернатива без `greetd`)* 🐟

Лёгкий пользовательский вариант без установки `greetd`: `systemd` автоматически логинит вас в `tty1`, а `fish` запускает `botyaradm` (с аварийным откатом на `fallback.sh`).

1. Скачайте проект в домашнюю папку:
   ```bash
   git clone https://github.com/dimasbotyara/botyaradm.git ~/.config/botyaradm
   chmod +x ~/.config/botyaradm/fallback.sh
   ```
2. Настройте автологин `getty@tty1`:
   ```bash
   sudo systemctl edit getty@tty1
   ```
   Впишите (заменив `your_username` на вашего пользователя):
   ```ini
   [Service]
   ExecStart=
   ExecStart=-/sbin/agetty --autologin your_username --noclear %I $TERM
   ```
3. Добавьте блок запуска в `~/.config/fish/config.fish`:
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

### Способ 3: Autologin на `tty1` + Bash / Zsh 🐚

Если вы используете `bash` (`~/.bash_profile`) или `zsh` (`~/.zprofile`), настройте `getty@tty1` как выше и добавьте:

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

### Способ 4: Автономный `systemd`-сервис (без `greetd` и без shell-autologin) ⚙️

1. Склонируйте проект в `/opt/botyaradm`:
   ```bash
   sudo git clone https://github.com/dimasbotyara/botyaradm.git /opt/botyaradm
   sudo chmod +x /opt/botyaradm/fallback.sh
   ```
2. Создайте `/etc/systemd/system/botyaradm.service`:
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
3. Включите сервис:
   ```bash
   sudo systemctl disable getty@tty1
   sudo systemctl enable botyaradm.service
   ```

---

### Способ 5: Ручной запуск из любого TTY 💻

Запустить `botyaradm` вручную можно из любой голой консоли (TTY):

```bash
python3 ~/.config/botyaradm/main.py
```

---

## 🚪 «Выход» в DE возвращает не в меню, а в голый `tty` — что делать

Симптом: нажимаете **«Выход»** в XFCE/KDE/GNOME, в логе Xorg появляется
`Server terminated successfully (0)`, и вместо экрана входа `botyaradm`
вы оказываетесь в обычной текстовой консоли с `login:`.

Это не «сломанный выход» из DE: сессия завершается правильно (код `0`).
Ломается следующий шаг — `greetd` должен заново запустить команду из
`[default_session]` (`botyaradm --greetd`). Если эта команда завершилась
раньше, чем создала сессию, `greetd` пишет в журнал

```text
greetd: error: check_children: greeter exited without creating a session
```

и сам выходит с ошибкой. Тогда в игру вступает `systemd`: `Restart=always`
поднимает `greetd` снова, но после **5 падений за 10 секунд** юнит уходит
в `failed (start-limit-hit)` и больше не перезапускается — VT остаётся
в текстовом режиме, и его забирает обычный `getty`. Отсюда ощущение
«меня выкинуло в tty».

### Как это исправлено в botyaradm

1. **Экран входа больше не «умирает».** В режиме `greetd` любые ошибки
   (нет `startx`, нет прав на `/var/lib/botyaradm`, Ctrl+C, отмена мастера
   настройки) показывают причину и **перезапускают сам процесс гриттера**
   через `execv` — PID и сокет `$GREETD_SOCK` сохраняются, поэтому для
   `greetd` это всё тот же гриттер и его лимит перезапусков не тратится.
2. **Drop-in `greetd.service` без лимита.** `greetd-install.sh` кладёт
   [`greetd-restart.conf`](greetd-restart.conf) в
   `/etc/systemd/system/greetd.service.d/restart.conf`: `StartLimitIntervalSec=0`
   и `Restart=always`, `RestartSec=2`. Теперь экран входа поднимается
   заново сколько угодно раз, а не 5.
3. **`getty` не конфликтует с выбранным VT.** Установщик дополнительно
   пишет `greetd.service.d/vt.conf` с `Conflicts=getty@ttyN.service` для
   VT из `vt = N` (штатный unit конфликтует только с `getty@tty1`).
4. **Видно, что гриттер перезапустился.** После «Выхода» из DE в tty/журнале
   появляется строка
   `[botyaradm] Возврат из сессии (tty1, boot 1a2b3c4d) — запускаю экран входа…`.
5. **Аварийный `fallback.sh`** запускает `startx` с `-- vtN -keeptty`, чтобы
   Xorg не уезжал на другой VT и не терял controlling tty.

### Если вы всё-таки оказались в `tty`

```bash
# 1. Причина: почему гриттер не поднялся
journalctl -b -u greetd.service -n 50 --no-pager

# 2. Если видите "start-limit-hit" — сброс лимита и перезапуск
sudo systemctl reset-failed greetd
sudo systemctl restart greetd

# 3. Поставить drop-in'ы из этого репозитория (лечит причину, а не симптом)
sudo /opt/botyaradm/greetd-install.sh
```

Частые причины в журнале:

| Запись в журнале | Что делать |
| --- | --- |
| `Failed to execute /opt/botyaradm/main.py` / `Permission denied` | `sudo chmod -R a+rX /opt/botyaradm` |
| `Ошибка импорта: No module named 'curses'` | переустановить Python с модулем `curses` |
| `x11_missing_startx` / `startx: command not found` | поставить `xorg-xinit` (`xinit`), см. раздел «Требования» |
| `greeter exited without creating a session` + `start-limit-hit` | переустановить drop-in'ы: `sudo /opt/botyaradm/greetd-install.sh` |

---

## 🗑️ Удаление `botyaradm` (`--uninstall`)

Удалить `botyaradm` можно в любой момент (как из обычного графического терминала внутри DE, так и из TTY) с помощью параметра `--uninstall`:

```bash
# Если устанавливали через greetd-install.sh:
botyaradm --uninstall
# или:
python3 /opt/botyaradm/main.py --uninstall

# Если устанавливали в домашнюю папку:
python3 ~/.config/botyaradm/main.py --uninstall
```

Что делает мастер удаления `--uninstall`:
1. **Автоматически находит все способы установки**:
   - интеграцию `greetd` (`/etc/greetd/config.toml` с восстановлением бэкапа, правило Polkit, отключение сервиса `greetd`);
   - системный сервис `/etc/systemd/system/botyaradm.service`;
   - автологин `getty@tty1` (`/etc/systemd/system/getty@tty1.service.d/*.conf` — с вопросом, нужно ли его убирать);
   - блоки автозапуска в `~/.config/fish/config.fish`, `~/.bash_profile`, `~/.zprofile` и др. (аккуратно вырезает только блок `botyaradm`, сохраняя резервную копию `.bak.botyaradm`) и временный `~/.xinitrc.botyaradm`;
   - команду `/usr/local/bin/botyaradm`.
2. **Проверяет установленные в системе дисплей-менеджеры** (`sddm`, `gdm` / `gdm3`, `lightdm`, `ly`, `lxdm`, `slim`, `xdm`, `cosmic-greeter` и др.):
   - показывает список реально установленных DM (подсвечивая тот, который был включён у вас до установки `botyaradm`);
   - позволяет ввести имя любого другого DM вручную (с автоматической проверкой, установлен ли его бинарник/сервис в системе);
   - либо выбрать пункт **«Не включать никакой DM (оставить чистый вход через TTY)»**!
3. **Удаляет папки `botyaradm`** (`/opt/botyaradm`, `~/.config/botyaradm`, `/var/lib/botyaradm` и директорию запуска).

---

## ⌨️ Управление и CLI-параметры

### Горячие клавиши в TUI

| Клавиша | Действие |
| --- | --- |
| `↑` / `↓` или `k` / `j` | Перемещение по списку (с зацикливанием) |
| `1` – `9`, `0` | Быстрый запуск пунктов 1–10 |
| `Home` / `End` или `g` / `G` | Переход в начало / конец списка |
| `PgUp` / `PgDn` | Пролистывание на страницу вверх / вниз |
| `Enter` | Запустить выбранную DE/WM |
| `w` | Открыть меню настроек (тема, расписание, скрытие тем, юзер, пароль) |
| `p` | Открыть меню питания (перезагрузка / выключение / спящий режим) |
| `/` | Поиск по темам, фильтрам или настройкам (`botyaramatch`) |
| `Любая клавиша` (при таймере) | Отменить автозапуск |
| `q` / `Esc` / `Ctrl+C` | Выйти / отменить |

### Параметры командной строки (`main.py`)

| Параметр | Описание |
| --- | --- |
| `-h`, `--help` | Показать справку на языке из настроек (или `-l ru`/`-l en`) |
| `-v`, `--version` | Показать идентификатор версии приложения (регистр опции не важен) |
| `-m`, `--minimal` | Минималистичный цветной выбор и реальный запуск DE/WM в терминале без curses |
| `-s`, `--settings` | Открыть настройки (вместе с `-m` / `-ms` — минималистичное цветное меню настроек с выборами) |
| `-c`, `--config` | Выбрать установленный терминальный редактор и открыть активный `settings.json` |
| `-g`, `--greetd` | Запуск в режиме greeter для демона `greetd` (использует сокет `$GREETD_SOCK`) |
| `-w`, `--setup`, `--wizard` | Принудительно открыть мастер первоначальной настройки (Setup Wizard) |
| `-e`, `--launch SESSION` | Прямой запуск указанной DE/WM по имени, команде или нечёткому поиску (`--session`) |
| `--power ACTION` | Управление питанием из CLI: `reboot`, `poweroff` или `suspend` |
| `-t`, `--theme SPEC` | Переопределить тему для этого запуска (ID, имя, `random`, `random_dark` и др.) |
| `-l`, `--lang CODE` | Переопределить язык интерфейса на этот запуск (`ru` \| `en`) |
| `-u`, `--user NAME` | Выбрать пользователя; допустима также форма `--user=NAME` |
| `-n`, `--no-autostart` | Отключить таймер автовыбора сессии для текущего запуска |
| `--timeout SEC` | Переопределить таймаут автозапуска для этого запуска (`0..300`) |
| `--password`, `--no-password` | Переопределить запрос пароля только для этого запуска |
| `--logo STYLE`, `--no-logo` | Переопределить стиль ASCII-логотипа (`classic`, `block`, `cat`...) или скрыть его |
| `--pointer=SYM` | Переопределить символ указателя (`>>`, `>`, `->`, ...) |
| `--border-style STYLE` | Переопределить стиль рамок меню (`classic`, `rounded`, `single`, `double`, `heavy`, `dashed`, `blocks`, `ascii_double`, `minimal_line`) |
| `--no-borders`, `--no-hints`, `--no-status-bar`, `--no-greeting`, `--no-clear` | Отключить рамки, подсказки, строку статуса, приветствие или очистку экрана |
| `--12h` / `--24h` | Переопределить формат часов на этот запуск |
| `--color`, `--no-color` | Принудительно включить или отключить ANSI-цвета (`--monochrome`) |
| `-d`, `--dry-run` | Симуляция запуска сессии / питания / изменения настроек без выполнения |
| `--status`, `--doctor`, `--check` | Сводка состояния, полная диагностика системы или проверка curses/TTY |
| `--list-sessions`, `--list-themes`, `--list-users`, `--list-ascii` | Цветные списки сессий, тем (с палитрами), пользователей и стилей ASCII |
| `--preview-logo [STYLE]` | Вывести текущий или указанный ASCII-логотип в цветах активной темы |
| `--history`, `--clear-history` | Показать или очистить историю запусков (`history.json`) |
| `--config-path`, `--show-config` | Показать пути к файлам конфигурации или содержимое `settings.json` |
| `--get KEY`, `--set KEY=VALUE`, `--reset` | Прочитать, изменить и сохранить настройку (можно повторять) или сбросить к стандартным |
| `--export-config FILE`, `--import-config FILE` | Экспорт или импорт `settings.json` (поддерживается `-` для stdin/stdout) |
| `--update` | Проверить и установить обновления через `git pull --ff-only` |
| `-j`, `--json`, `-y`, `--yes` | Вывод в JSON для инфо-команд и автоподтверждение CLI-запросов |
| `--uninstall` | Интерактивное полное удаление `botyaradm` и возврат дисплей-менеджера |

Параметры можно комбинировать, например `botyaradm -m -s` (или `-ms`) открывает минималистичное цветное меню настроек с выборами прямо в терминале, `botyaradm -m -t tokyo_night` запускает минимальный цветной выбор DE/WM в теме Tokyo Night, а `botyaradm --set theme=nord language=ru` сохраняет настройки одной командой. Регистр **имён опций** не важен (`-V` равно `-v`); значения, например имя пользователя, чувствительны к регистру. Неизвестные параметры выводят сообщение об ошибке и справку.

---

## 🕐 Расписание тем по времени

botyaradm умеет автоматически менять тему оформления в зависимости от часа суток.

1. В главном меню нажмите `w`, чтобы открыть **Настройки**.
2. Выберите пункт **«Темы по времени (расписание)»** и нажмите `Enter`.
3. В открывшемся меню:
   - первая строка — переключатель **«Использовать расписание тем»** (`Enter` или `Space` — вкл/выкл);
   - далее 24 строки часов: `00:00`, `01:00`, … `23:00` (в 12ч режиме — `12:00 AM`, `01:00 AM`, … `11:00 PM`);
   - на любом часе нажмите `Enter`, чтобы выбрать тему для этого часа;
   - **«Готовые пресеты расписания»** — быстрая настройка популярных сценариев в один клик;
   - последняя строка — **«Сбросить все часы»**.
4. В выборе темы доступны:
   - **«Без изменений»** — оставить тему предыдущего часа (значение по умолчанию);
   - **«Установленная тема в приложении»** — вернуть основную тему, выбранную в настройках приложения;
   - **случайные режимы**: «Случайная тема», «Случайная (только светлые)», «Случайная (только тёмные)»;
   - **случайная тема семейства**: «Случайная: Catppuccin», «Случайная светлая: Gruvbox», «Случайная тёмная: Ayu» и т.д.;
   - любая из видимых (не скрытых) тем каталога.

Выбор сопровождается живым предпросмотром цветов прямо при прокрутке стрелками.

Особенности:
- **«Без изменений» наследует тему по кругу**: час без назначения берёт тему ближайшего предыдущего назначенного часа (через полночь: `0 → 23 → 22 → …`). Например, если задать `08:00 = Catppuccin Latte` и `20:00 = Catppuccin Mocha`, то с 08:00 до 19:00 будет светлая Latte, а с 20:00 до 07:00 — тёмная Mocha. Если ни один час не назначен, используется основная тема из настроек.
- Унаследованный час показывает ровно ту же тему, что и исходный: случайная тема разрешается с привязкой к часу назначения, поэтому «Без изменений» не «перекручивает» случайную тему заново.
- Случайная тема выбирается детерминированно по сиду «дата + час», поэтому в течение часа она стабильна (меню не «мигает» разными темами), а с новым часом или днём меняется.
- Основную тему оформления (пункт **«Тема оформления»**) тоже можно сделать случайной — все случайные режимы доступны в её выборе, как и в расписании.
- Расписание применяется на лету: если оставить главное меню открытым, при наступлении часа с назначенной темой интерфейс перекрасится автоматически.
- Настройки расписания хранятся в `settings.json` (`theme_schedule_enabled` и `theme_schedule`).
- **В настройках видно обе темы сразу**: строка **«Тема оформления»** показывает тему приложения и тему, которую сейчас подставляет расписание, — например, `Gruvbox Dark (Tokyo Night Storm)`. В скобках — тема по времени; если расписание выключено, на текущий час выбрано «Установленная тема в приложении» или темы совпали, скобок нет. Случайные режимы показываются той темой, которая выпала в данный момент.

---

## 🔎 Поиск по темам

В любом экране выбора темы (основная тема, расписание по часам, мастер первого запуска) работает поиск:

1. Нажмите `/` — появится строка поиска.
2. Начните вводить название (или часть) темы — список фильтруется прямо по мере набора, а живой предпросмотр показывает тему под курсором.
3. `↑`/`↓` — навигация по найденным, `Enter` — выбрать, `Backspace` — стереть символ, `Esc` — отменить поиск и вернуть полный список.

Поиск работает на встроенной библиотеке [**botyaramatch**](https://github.com/dimasbotyara/botyaramatch) (MIT, встроена в репозиторий, без внешних зависимостей):

- **Нечёткое сравнение** (Levenshtein + триграммы) — прощает опечатки: `gruvboks` → Gruvbox, `nrd` → Nord.
- **Подстрока и префикс** — `cat` → Catppuccin, `mocha` → Catppuccin Mocha.
- **Нормализация ё/е и регистра** — `Ёлка` и `елка` считаются одинаковыми.
- **Исправление раскладки** — если набрали в другой раскладке, поиск поймёт: `тщкв` → `nord`, `руддщ` → `hello`.
- **Поиск по описаниям** — например, `янтарь` найдёт темы с янтарным акцентом.

---

## ⚙️ Конфигурация (`config.py`)

Основные параметры в [`config.py`](config.py):

- `BOTYARADM_DIR` — автоматически использует единую папку `/var/lib/botyaradm` (если она создана — общая и для `greetd`, и для команды `botyaradm` из TTY), либо `~/.config/botyaradm` при локальной пользовательской установке (также можно переопределить через переменную `BOTYARADM_CONFIG_DIR`).
- `USERNAME` — запасное имя пользователя до прохождения мастера настройки.
- `AUTO_SELECT_TIMEOUT` — задержка в секундах перед автозапуском последней сессии (`0` отключает автозапуск).
- `SHOW_ASCII_LOGO` — показывать или скрывать ASCII-логотип в шапке.
- `SHOW_SESSION_TYPE` — отображать бейджи `[X11]`, `[Wayland]`, `[TTY]`.
- `SHOW_STATUS_BAR` — отображать строку с временем, пользователем и числом сессий.
- `DEFAULT_THEME` — тема по умолчанию до прохождения мастера настройки (`"botyaradm_classic"`).
- `KNOWN_SESSIONS` — словарь резервных команд DE/WM на случай отсутствия `.desktop` файлов.

---

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
