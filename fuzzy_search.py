"""
fuzzy_search.py — Поиск по спискам TUI (темы и др.) на основе botyaramatch.

Использует встроенную (vendored) библиотеку botyaramatch
(https://github.com/dimasbotyara/botyaramatch, MIT): нормализацию ё/е,
исправление клавиатурной раскладки (ghbdtn → привет) и нечёткое сравнение
(Levenshtein + триграммы). Поверх нечёткого сравнения добавлен буст за
вхождение подстроки, чтобы поиск-по-мере-набора хорошо ловил префиксы и
части названий тем (например, «catpu» → Catppuccin).
"""

from botyaramatch import normalize, score, switch_layout

# Минимальный итоговый балл, чтобы пункт попал в выдачу поиска.
SEARCH_THRESHOLD = 0.3


def _substring_score(query: str, text: str) -> float:
    """Балл за вхождение подстроки: префикс ценнее, короткие имена ценнее."""
    if not query or query not in text:
        return 0.0
    length_ratio = len(query) / max(len(text), 1)
    base = 0.85 + 0.1 * length_ratio
    if text.startswith(query):
        base += 0.05
    return min(base, 1.0)


def filter_indices(
    query: str,
    items: list[tuple[str, str]],
    threshold: float = SEARCH_THRESHOLD,
) -> list[int]:
    """
    Фильтрует и ранжирует пункты списка под поисковый запрос.

    items — список пар (заголовок, описание). Возвращает список индексов
    исходного списка в порядке убывания релевантности. Пустой запрос
    возвращает все индексы в исходном порядке.

    Поиск учитывает заголовок и описание, нормализует ё/е и регистр,
    пробует исправление раскладки и комбинирует подстроку с нечётким
    сравнением (Levenshtein и триграммы) из botyaramatch.
    """
    q = normalize(query)
    if not q:
        return list(range(len(items)))

    # Вариант запроса в противоположной раскладке (руддщ → hello).
    q_layout = normalize(switch_layout(query))
    queries = [q]
    if q_layout and q_layout != q:
        queries.append(q_layout)

    scored: list[tuple[float, int]] = []
    for idx, (label, desc) in enumerate(items):
        label_n = normalize(label)
        desc_n = normalize(desc) if desc else ""
        # Сравниваем как с названием целиком, так и с отдельными словами —
        # так частичные слова («catpu» → catppuccin) ранжируются корректно.
        targets = [label_n] + label_n.split()
        best = 0.0
        for qq in queries:
            # 1) Вхождение подстроки — самый сильный сигнал.
            best = max(best, _substring_score(qq, label_n))
            if desc_n:
                # Вхождение в описании чуть слабее, чем в названии.
                best = max(best, _substring_score(qq, desc_n) * 0.82)
            # 2) Нечёткое сравнение (опечатки, перестановки) по словам.
            for target in targets:
                best = max(best, score(qq, target, method="levenshtein", normalize=False))
                best = max(best, 0.9 * score(qq, target, method="trigram", normalize=False))
        if best >= threshold:
            scored.append((best, idx))

    # Сортировка по убыванию балла; при равенстве — исходный порядок.
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [idx for _score, idx in scored]
