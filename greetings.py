"""
greetings.py — 100+ приветствий на русском, зависящих от времени суток.
Каждый раз случайное — dimasbotyara никогда не увидит одно и то же дважды подряд.
"""

import random
from datetime import datetime

from i18n import get_language

# ─── Приветствия по времени суток ──────────────────────
# Ночь:    00:00 — 04:59
# Раннее утро: 05:00 — 06:59
# Утро:    07:00 — 11:59
# День:    12:00 — 16:59
# Вечер:   17:00 — 20:59
# Поздний вечер: 21:00 — 23:59

_GREETINGS = {
    "night": [
        "Доброй ночи, {name}! Какую DE/WM желаешь загрузить?",
        "Не спится, {name}? Выбирай среду — и за дело!",
        "Тишина, ночь, код... Что запускаем, {name}?",
        "Полуночный кодер {name} на связи! Какую среду поднимаем?",
        "Ночной сеанс, {name}! Какой WM достоин этой ночи?",
        "Звёзды светят, {name} не спит. Что загружаем?",
        "3 часа ночи — лучшее время для кода. Что запускаем, {name}?",
        "Ночные совы выбирают... Что сегодня, {name}?",
        "Пока все спят, {name} выбирает среду рабочего стола!",
        "Кофе готов? Тогда выбирай DE, {name}!",
        "Ночной режим активирован! Что запускаем, {name}?",
        "Луна в небе, {name} за компом. Классика!",
        "{name}, ты реально не спишь? Ладно, выбирай DE!",
        "В ночи рождаются лучшие идеи. Какую среду, {name}?",
        "Тихий час? Не для {name}! Выбирай окружение!",
        "Пока мир спит, {name} загружает DE. Уважение!",
        "Ночь — время хакеров. Что запускаем, {name}?",
    ],
    "early_morning": [
        "Ранняя пташка {name}! Какую среду запускаем?",
        "Рассвет близко, {name}! Выбирай DE/WM!",
        "Раннее утро — продуктивное утро! Что загружаем, {name}?",
        "Солнце ещё не встало, а {name} уже тут! Выбирай!",
        "5 утра, {name}? Серьёзно? Ладно, что запускаем?",
        "Ранний старт, {name}! Какую среду поднимем?",
        "Пока все в кроватях — {name} уже выбирает WM!",
        "Первый луч солнца — первый `startx`. Что выбираешь, {name}?",
        "Доброе раннее утро, {name}! DE ждут!",
        "Жаворонок {name} на месте! Какую среду?",
        "Рассветные воины не спят — они выбирают DE! Верно, {name}?",
        "Утренняя заря и {name} уже за терминалом!",
        "Кто рано встаёт — тому {name} DE подаёт!",
    ],
    "morning": [
        "Доброе утро, {name}! Какую среду загрузим?",
        "Утречко, {name}! Что запускаем сегодня?",
        "С добрым утром! Выбирай DE/WM, {name}!",
        "Утро начинается не с кофе, а с выбора DE! Верно, {name}?",
        "Утренний {name} выбирает среду рабочего стола!",
        "Хорошее утро для хорошего WM! Что выберешь, {name}?",
        "Проснулся — выбрал DE — завоевал мир! Начинай, {name}!",
        "Завтрак может подождать. Какую среду, {name}?",
        "Солнце светит, птицы поют, {name} выбирает WM!",
        "Утренний ритуал: кофе → DE → код. Что запускаем, {name}?",
        "С новым днём, {name}! Какое окружение на сегодня?",
        "Добрейшее утро, {name}! Время выбирать!",
        "Утренний бриз и свежий WM — что может быть лучше, {name}?",
        "Встал, потянулся, выбрал DE. Классика, {name}!",
        "Доброе утро! Какой рабочий стол сегодня, {name}?",
        "Новый день — новые возможности! Что загружаем, {name}?",
        "{name} online! Какую DE заряжаем?",
    ],
    "day": [
        "Добрый день, {name}! Какую среду запустим?",
        "Дневной сеанс, {name}! Выбирай DE!",
        "В разгаре дня {name} выбирает WM! Какой?",
        "Обеденный перерыв? Нет, выбор DE! Давай, {name}!",
        "День в самом разгаре! Что запускаем, {name}?",
        "Продуктивный день начинается с правильного DE, {name}!",
        "Солнце в зените, {name} в терминале! Выбирай!",
        "{name}, рабочий день не ждёт! Какую среду?",
        "Полдень — отличное время для выбора WM, {name}!",
        "Середина дня, {name}! Какой DE поднимем?",
        "Дневная сессия {name}! Что на повестке?",
        "День прекрасен, когда есть правильный WM! Выбирай, {name}!",
        "Пора работать, {name}! Но сначала — DE!",
        "Энергия дня зовёт! Какую среду выберешь, {name}?",
        "Добрый день! {name}, время определиться с DE!",
        "{name} врывается в день! Какой WM берём?",
        "Дневной марафон начинается! Выбирай среду, {name}!",
    ],
    "evening": [
        "Добрый вечер, {name}! Какую среду желаешь?",
        "Вечерний {name}! Что запускаем на вечер?",
        "Вечер — время для любимого WM, {name}!",
        "Закат, чай, код. Какую среду, {name}?",
        "Вечерний сеанс, {name}! Выбирай DE!",
        "День прошёл, но {name} ещё в строю! Какой WM?",
        "Добрый вечер! Уютный WM для уютного вечера, {name}?",
        "Вечерние посиделки начинаются с DE! Какой, {name}?",
        "Золотой час — золотой выбор DE, {name}!",
        "Вечер, {name}. Лампа горит, терминал ждёт. Какую среду?",
        "{name}, вечер создан для продуктивности! Какой WM?",
        "Вечернее настроение, {name}? Подберём идеальный DE!",
        "Солнце садится, {name} садится за комп! Выбирай!",
        "Вечерний ритуал: DE → код → победа! Верно, {name}?",
        "Тёплый вечер заслуживает крутого WM, {name}!",
        "Вечер добрый, {name}! Что загружаем?",
    ],
    "late_evening": [
        "Поздний вечер, {name}! Последний заход — какую DE?",
        "Почти ночь, {name}. Какую среду запускаем?",
        "Вечер плавно переходит в ночь... Что загружаем, {name}?",
        "Поздновато, {name}! Но кто считает? Какой WM?",
        "Между вечером и ночью — {name} выбирает DE!",
        "{name}, ещё не спишь? Отлично! Какую среду?",
        "Поздний вечерок, {name}. Уютный WM на ночь?",
        "22:00+, {name} всё ещё за делом! Какой DE?",
        "Вечер на исходе, но {name} только начинает! Выбирай!",
        "Поздний вечер — тихий код. Какую среду, {name}?",
        "Ночь близко, {name}. Какой WM проводит тебя в неё?",
        "Последний рабочий сеанс, {name}? Какую DE?",
        "{name}, завтра можно поспать. А сейчас — какой WM?",
    ],
}

_GREETINGS_EN = {
    "night": [
        "Good night, {name}! Which DE/WM shall we boot?",
        "Still awake, {name}? Pick an environment and let's go!",
        "Silence, night, code... What are we launching, {name}?",
        "Midnight coder {name} online! Which WM tonight?",
        "Night session, {name}! Which desktop deserves this hour?",
        "Stars are out and {name} is still here. What's the pick?",
        "3 AM is prime coding time. What are we starting, {name}?",
        "Night owls choose... What's tonight's pick, {name}?",
        "While everyone sleeps, {name} boots a fresh desktop!",
        "Coffee ready? Then pick your DE, {name}!",
        "Night mode activated! What are we launching, {name}?",
        "Moon in the sky, {name} at the TTY. Classic!",
        "{name}, really still awake? Alright, pick your DE!",
        "The best ideas are born at night. Which session, {name}?",
    ],
    "early_morning": [
        "Early bird {name}! Which environment are we launching?",
        "Dawn is breaking, {name}! Pick your DE/WM!",
        "Early morning means productive morning! What's loading, {name}?",
        "The sun isn't even up and {name} is already here!",
        "5 AM, {name}? Respect! What are we starting?",
        "Early start, {name}! Which session shall we bring up?",
        "Everyone's still in bed while {name} is picking a WM!",
        "First ray of sun, first `startx`. Your pick, {name}?",
        "Good early morning, {name}! Your desktops await!",
        "Dawn warriors don't sleep — they boot Linux! Right, {name}?",
    ],
    "morning": [
        "Good morning, {name}! Which desktop shall we load?",
        "Morning, {name}! What are we launching today?",
        "Rise and shine! Pick your DE/WM, {name}!",
        "Mornings start with a great WM, not just coffee! Right, {name}?",
        "A fresh morning for a crisp WM! What's your choice, {name}?",
        "Wake up → pick DE → conquer the day! Go for it, {name}!",
        "Breakfast can wait. Which session, {name}?",
        "Sun is shining, birds are singing, {name} is picking a WM!",
        "Morning ritual: coffee → DE → code. What's loading, {name}?",
        "New day, new possibilities! What are we booting, {name}?",
        "{name} is online! Which DE are we firing up?",
        "Good morning! Which workspace for today, {name}?",
    ],
    "day": [
        "Good afternoon, {name}! Which environment shall we start?",
        "Daytime session, {name}! Pick your DE!",
        "Middle of the day and {name} is choosing a WM! Which one?",
        "Lunch break? Nope, DE selection time! Go ahead, {name}!",
        "The day is in full swing! What are we launching, {name}?",
        "A productive day begins with the right DE, {name}!",
        "Sun at its peak, {name} at the TTY! Make your choice!",
        "{name}, the workday waits for no one! Which session?",
        "Noon is a great time for a clean WM, {name}!",
        "Time to get things done, {name}! First — pick a DE!",
        "Daytime marathon starts now! Choose your session, {name}!",
        "Good afternoon! Ready to dive in, {name}?",
    ],
    "evening": [
        "Good evening, {name}! Which desktop are you feeling?",
        "Evening session, {name}! What are we loading tonight?",
        "Evening is made for your favorite WM, {name}!",
        "Sunset, tea, code. Which environment, {name}?",
        "The day is winding down, {name} is still going strong! Which WM?",
        "Good evening! A cozy WM for a cozy night, {name}?",
        "Golden hour, golden choice of DE, {name}!",
        "Evening, {name}. Desk lamp on, terminal ready. Which session?",
        "{name}, evenings are built for focus! Which WM?",
        "Warm evening calls for a slick WM, {name}!",
        "Evening ritual: DE → code → victory! Right, {name}?",
        "Good evening, {name}! What shall we boot?",
    ],
    "late_evening": [
        "Late evening, {name}! One more session — which DE?",
        "Almost midnight, {name}. Which desktop are we starting?",
        "Evening fading into night... What's loading, {name}?",
        "Getting late, {name}! Who's counting? Which WM?",
        "Between dusk and midnight — {name} picks a DE!",
        "{name}, still up? Awesome! Which environment?",
        "Late night vibes, {name}. A cozy WM for the night?",
        "22:00+ and {name} is still in the zone! Which DE?",
        "Late evening means quiet code. Which session, {name}?",
        "Night is near, {name}. Which WM will carry you through?",
        "{name}, sleep can wait till tomorrow. Which WM now?",
    ],
}

# Собираем последнее показанное приветствие, чтобы не повторяться
_last_greeting: str | None = None


def _get_period() -> str:
    """Определяем период суток по текущему часу."""
    hour = datetime.now().hour

    if 0 <= hour < 5:
        return "night"
    elif 5 <= hour < 7:
        return "early_morning"
    elif 7 <= hour < 12:
        return "morning"
    elif 12 <= hour < 17:
        return "day"
    elif 17 <= hour < 21:
        return "evening"
    else:
        return "late_evening"


def get_greeting(name: str, lang: str | None = None) -> str:
    """
    Возвращает случайное приветствие для текущего времени суток и языка.
    Гарантирует, что подряд не будет одно и то же.
    """
    global _last_greeting

    active_lang = lang if lang in ("ru", "en") else get_language()
    table = _GREETINGS_EN if active_lang == "en" else _GREETINGS

    period = _get_period()
    pool = table[period]

    # Если пул больше 1, исключаем последнее показанное
    if len(pool) > 1 and _last_greeting in pool:
        candidates = [g for g in pool if g != _last_greeting]
    else:
        candidates = pool

    greeting = random.choice(candidates)
    _last_greeting = greeting

    return greeting.format(name=name)
