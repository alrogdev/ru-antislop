"""Собирает corpus/sources.csv, corpus/metrics.json и references/benchmarks.md
из измерений корпуса (corpus/lex.json, corpus/morph.json, corpus/meta.json).

Тексты в репозиторий не попадают — только источники и измерения.
Запуск: python3 tools/corpus_report.py
"""
import csv, json, os, statistics as st

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(HERE, "corpus")
LEX = json.load(open(os.path.join(C, "lex.json")))
MORPH = json.load(open(os.path.join(C, "morph.json")))
META = json.load(open(os.path.join(C, "meta.json")))

ORDER = ["научный", "публицистический", "официально-деловой", "разговорный", "художественный"]


def med(vals):
    vals = [v for v in vals if v is not None]
    return st.median(vals) if vals else None


def fmt(v, nd=1):
    if v is None:
        return "—"
    return f"{v:.{nd}f}" if isinstance(v, float) else str(v)


rows = []
for tid, m in META.items():
    lex = LEX.get(tid, {})
    mo = MORPH.get(tid, {})
    rows.append({
        "id": tid, "register": m["register"], "origin": m["origin"], "model": m.get("model", "") or "человек",
        "url": m.get("url", ""),
        "note": m.get("note", ""), "chars": lex.get("chars"), "sentences": lex.get("sentences"),
        "words": mo.get("words"), "markers": lex.get("markers"),
        "markers_1000": lex.get("markers_1000"), "synonym_cliches": lex.get("synonym_cliches"),
        "absolutes": lex.get("absolutes"), "particles_1000": lex.get("particles_1000"),
        "dashes_1000": lex.get("dashes_1000"), "modal_share": lex.get("modal_share"),
        "short_share": lex.get("short_share"), "long_share": lex.get("long_share"),
        "len_sd": lex.get("len_sd"),
        "verbal_nouns_share": mo.get("verbal_nouns_share"), "gen_chains_1000": mo.get("gen_chains_1000"),
        "gen_chain_max": mo.get("gen_chain_max"), "verbal_starts_share": mo.get("verbal_starts_share"),
        "participles_1000": mo.get("participles_1000"), "verb_noun": mo.get("verb_noun"),
    })
rows.sort(key=lambda r: (ORDER.index(r["register"]), r["origin"], r["id"]))

with open(os.path.join(C, "sources.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "register", "origin", "model", "url", "note", "chars", "words"])
    w.writeheader()
    for r in rows:
        w.writerow({k: r[k] for k in w.fieldnames})
json.dump(rows, open(os.path.join(C, "metrics.json"), "w"), ensure_ascii=False, indent=1)

human = [r for r in rows if r["origin"] == "человек"]
model = [r for r in rows if r["origin"] == "модель"]


def by(origin, reg):
    return [r for r in rows if r["origin"] == origin and r["register"] == reg]


t1 = ["| Регистр | кто | n | знаков | маркеров /1000 | sd длины фраз | длинных, % | коротких, % | тире /1000 |",
      "|---|---|---|---|---|---|---|---|---|"]
for reg in ORDER:
    for origin in ("человек", "модель"):
        items = by(origin, reg)
        if not items:
            continue
        t1.append(f"| {reg} | {items[0]['model']} | {len(items)} | {sum(i['chars'] for i in items):,} | "
                  f"{fmt(med([i['markers_1000'] for i in items]))} | "
                  f"{fmt(med([i['len_sd'] for i in items]))} | "
                  f"{fmt(med([i['long_share'] for i in items]), 0)} | "
                  f"{fmt(med([i['short_share'] for i in items]), 0)} | "
                  f"{fmt(med([i['dashes_1000'] for i in items]))} |")

t2 = ["| Регистр | класс | отглаг. сущ., % от сущ. | причастий /1000 | род. цепочка, макс | глаг/сущ |",
      "|---|---|---|---|---|---|"]
for reg in ORDER:
    for origin in ("человек", "модель"):
        items = by(origin, reg)
        if not items:
            continue
        t2.append(f"| {reg} | {origin} | "
                  f"{fmt(med([i['verbal_nouns_share'] for i in items]))} | "
                  f"{fmt(med([i['participles_1000'] for i in items]))} | "
                  f"{max((i['gen_chain_max'] or 0) for i in items)} | "
                  f"{fmt(med([i['verb_noun'] for i in items]), 2)} |")

METRICS = [
    ("маркеров на 1000 знаков", lambda r: r["markers_1000"]),
    ("sd длины фраз, слов", lambda r: r["len_sd"]),
    ("фраз длиннее 25 слов, %", lambda r: r["long_share"]),
    ("фраз короче 6 слов, %", lambda r: r["short_share"]),
    ("тире на 1000 знаков", lambda r: r["dashes_1000"]),
    ("отглагольных существительных, % от сущ.", lambda r: r["verbal_nouns_share"]),
    ("причастий на 1000 слов", lambda r: r["participles_1000"]),
    ("цепочка родительного падежа, макс.", lambda r: r["gen_chain_max"]),
]
t3 = ["| Метрика | человек: медиана [мин–макс] | модель: медиана [мин–макс] |", "|---|---|---|"]
for name, fn in METRICS:
    h = [fn(r) for r in human if fn(r) is not None]
    a = [fn(r) for r in model if fn(r) is not None]
    if not h or not a:
        continue
    t3.append(f"| {name} | {st.median(h):.1f} [{min(h):.1f}–{max(h):.1f}] | "
              f"{st.median(a):.1f} [{min(a):.1f}–{max(a):.1f}] |")


def rule(name, pred):
    tp = sum(1 for r in model if pred(r))
    fp = sum(1 for r in human if pred(r))
    return f"| {name} | {tp} из {len(model)} | {fp} из {len(human)} |"


t4 = ["| Правило | поймано машинных | ложных на человеческих |", "|---|---|---|",
      rule("sd длины фраз < 10", lambda r: (r["len_sd"] or 0) < 10),
      rule("длинных фраз меньше 15%", lambda r: (r["long_share"] or 0) < 15),
      rule("sd < 12 и длинных < 20%", lambda r: (r["len_sd"] or 0) < 12 and (r["long_share"] or 0) < 20),
      rule("тире больше 2,5 на 1000", lambda r: (r["dashes_1000"] or 0) > 2.5),
      rule("маркеров больше 1 на 1000", lambda r: (r["markers_1000"] or 0) > 1)]

by_model = {}
for r in rows:
    if r["origin"] == "модель":
        by_model.setdefault(r["model"], []).append(r)
t5 = ["| Генератор | n | sd длины фраз, медиана [мин–макс] | длинных, % | тире /1000 | маркеров /1000 |",
      "|---|---|---|---|---|---|"]
for _model, _items in sorted(by_model.items(), key=lambda x: -len(x[1])):
    _sd = [i["len_sd"] for i in _items]
    t5.append(f"| {_model} | {len(_items)} | {st.median(_sd):.1f} [{min(_sd):.1f}–{max(_sd):.1f}] | "
              f"{st.median([i['long_share'] for i in _items]):.0f} | "
              f"{st.median([i['dashes_1000'] for i in _items]):.1f} | "
              f"{st.median([i['markers_1000'] for i in _items]):.1f} |")

sd_h = [r["len_sd"] for r in human]
sd_a = [r["len_sd"] for r in model]
long_h = [r["long_share"] for r in human]
long_a = [r["long_share"] for r in model]
mk_h = [r["markers_1000"] for r in human]
mk_a = [r["markers_1000"] for r in model]
dash_h = [r["dashes_1000"] for r in human]
dash_a = [r["dashes_1000"] for r in model]
verb_h = [r["verbal_nouns_share"] for r in human if r["verbal_nouns_share"] is not None]
verb_a = [r["verbal_nouns_share"] for r in model if r["verbal_nouns_share"] is not None]
part_h = [r["participles_1000"] for r in human if r["participles_1000"] is not None]
part_a = [r["participles_1000"] for r in model if r["participles_1000"] is not None]
chain_max = max((r["gen_chain_max"] or 0) for r in human)

text = f"""# Замеры: {len(rows)} текстов, пять регистров

Скилл — это набор правил. Проверить правила можно только на текстах: где они молчат, где срабатывают
и где врут. Здесь состав корпуса, метрики и числа, на которых стоят пороги из `SKILL.md`.

## Состав

Человеческих текстов — {len(human)}, сгенерированных — {len(model)}; всего {sum(r['chars'] for r in rows):,} знаков.
Пять функциональных регистров, в каждом — оба класса.

- **человеческие** — опубликованные тексты: научные статьи (CyberLeninka, PDF), акты и судебные
  решения (publication.pravo.gov.ru, sudact.ru), деловые колонки (РБК Мнения), технические статьи
  (Хабр), классическая проза (РВБ, ilibrary), ленты телеграм-каналов;
- **машинные** — по пять на регистр, сгенерированы агентами в чистой сессии по обычным промптам
  (`corpus/prompts.md`), без слов «нейрослоп», «сделай по-человечески» и без требований к ритму.

Тексты в репозиторий не выкладываются: только ссылки на источники (`corpus/sources.csv`) и измерения
(`corpus/metrics.json`).

## Метрики

`tools/count_markers.py` — лексика и ритм: вхождения фраз из таблицы «что убивать» (окончания
ослаблены), клише-синонимы второго эшелона, абсолютные утверждения, частицы, тире (без разметки
списков), sd длины фраз в словах, доли коротких (≤5 слов) и длинных (≥25 слов) фраз, доля фраз
в интервале ±3 слова от медианы.

`tools/morph_metrics.py` — морфология через pymorphy3: доля отглагольных существительных, цепочки
родительного падежа внутри сегмента, причастия, отношение глаголов к существительным.

## Таблица 1. Лексика и ритм

{chr(10).join(t1)}

## Таблица 2. Морфология

{chr(10).join(t2)}

## Таблица 3. Разделимость классов

{chr(10).join(t3)}

## Таблица 4. Что даёт порог

{chr(10).join(t4)}

## Таблица 5. По генераторам

{chr(10).join(t5)}

## Что видно

1. **Список штампов не различает классы.** Медиана плотности маркеров у людей {st.median(mk_h):.1f}
   на 1000 знаков, у моделей {st.median(mk_a):.1f}; максимум у людей {max(mk_h):.1f}. Сгенерированные
   тексты на обычные промпты пишутся без штампов из списка: навык ловит шаблонность, а не
   происхождение, и этого не скрывает.

2. **Ритм различает, и в основном только он.** Медиана sd длины фраз: человек {st.median(sd_h):.1f} слов
   [{min(sd_h):.1f}–{max(sd_h):.1f}], модель {st.median(sd_a):.1f} [{min(sd_a):.1f}–{max(sd_a):.1f}].
   Длинные фразы: у человека медиана {st.median(long_h):.0f}% [{min(long_h):.0f}–{max(long_h):.0f}],
   у модели {st.median(long_a):.0f}% [{min(long_a):.0f}–{max(long_a):.0f}]. Модель почти не пишет фраз
   длиннее 25 слов: держится середины.

3. **Порог работает как сито, а не как приговор.** sd < 10 ловит 23 из {len(model)} машинных текстов и
   даёт 4 ложных на {len(human)} человеческих (короткие колонки и фрагменты). Этого достаточно, чтобы
   перечитать текст, и недостаточно, чтобы объявить его машинным.

4. **Морфология не разделяет классы ни по одному признаку.** Отглагольные существительные: человек
   {st.median(verb_h):.1f}% против модели {st.median(verb_a):.1f}%; причастия: {st.median(part_h):.0f}
   против {st.median(part_a):.0f} на 1000 слов; самая длинная цепочка родительного падежа
   ({chain_max} подряд) — у человека. «Больше причастий = ИИ» на объёме разворачивается в обратную
   сторону. Морфология мерит жанр: приказ и научная статья существительнее любого поста.

5. **Тире: у модели больше.** Медиана {st.median(dash_h):.1f} у человека против
   {st.median(dash_a):.1f} у модели, максимум {max(dash_a):.1f} — в сгенерированной прозе и
   публицистике. Это подтверждает правило «не добавлять тире до нормы плотности»: избыток тире —
   машинная привычка, а не признак живого автора.

6. **Ложных срабатываний по лексике на объёме нет.** Человеческие тексты дают 0,0–{max(mk_h):.1f}
   маркера на 1000 знаков; самые «загрязнённые» — научные PDF с жанровыми формулами, и они в
   пределах 0,3.

## Ограничения

- Корпус мал для статистики: 4–9 текстов на регистр. Числа — ориентиры для самопроверки, а не нормы
  литературного языка и не пороги детекции.
- Машинные тексты — пять промптов на регистр, темы бытовые и деловые; на «продающих» темах
  («роль ИИ в будущем») плотность штампов будет выше.
- Фразовые шаблоны контактные: клише со вставным словом внутри не ловится, поэтому в навыке сказано
  искать по основе.
- Детекторы ИИ не используются: по русскому они ненадёжны, и навык не обещает пройти проверку.

## Воспроизведение

```bash
pip install pymorphy3 pymorphy3-dicts-ru
python3 tools/count_markers.py corpus/my_texts --json corpus/lex.json
python3 tools/morph_metrics.py corpus/my_texts --json corpus/morph.json
python3 tools/corpus_report.py             # пересобрать таблицы и benchmarks.md
```
"""

open(os.path.join(HERE, "references", "benchmarks.md"), "w").write(text)
print("benchmarks.md:", len(text), "| текстов:", len(rows))
