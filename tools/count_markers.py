#!/usr/bin/env python3
"""Считает лексические маркеры и ритм по текстам, используя таблицу «что убивать»
из SKILL.md этого же репозитория.

    python3 tools/count_markers.py corpus/my_texts          # каталог с *.txt
    python3 tools/count_markers.py corpus/my_texts --json out.json

Правила берутся из SKILL.md, чтобы скрипт и навык не расходились: изменили таблицу —
цифры изменились.
"""
import argparse, json, os, re, statistics as st

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(HERE, "SKILL.md")

SKIP_CATS = ("Накопление «который»", "Отсутствие неизвестного", "Навязчивое подлежащее")
UNCERT = r"не\s+проверено|данных\s+нет|по\s+оценк|оценк[аи]\s+затрат|неизвестн|предположительно|вероятно"
SYNONYM_CLICHES = {  # второй эшелон: чем заменяют штамп, оставляя ту же функцию
    "в настоящее время": r"в\s+настоящее\s+время",
    "отметим, что": r"отметим,?\s+что",
    "ключевой момент": r"ключевой\s+момент",
    "ниже": r"\bниже\b",
    "резюмируя": r"резюмир\w+",
    "подводя итог": r"подводя\s+итог",
}
ABSOLUTES = (r"\b(?:любой|любая|любое|любые|всегда|никогда|безусловно|несомненно|"
             r"один\s+из\s+наиболее|одн\w+\s+из\s+самых)\b|"
             r"\b(?:самый|самая|самое|самые|самых|самого|самой)\s+[а-яё]+")


def norm(s):
    return s.lower().replace("ё", "е")


def phrase_to_regex(phrase):
    """Ослабляет окончания: ищется основа, вставные слова внутри клише не учитываются."""
    parts = []
    for w in norm(phrase).split():
        core = re.sub(r"[^\w\-]", "", w)
        if not core:
            continue
        parts.append(re.escape(core[:-2]) + r"[а-яе]*" if len(core) > 4 else re.escape(core))
    p = r"\s+".join(parts)
    return p if len(re.sub(r"[^\w]", "", p)) >= 12 else None


def load_markers(skill_path=SKILL):
    text = open(skill_path).read()
    seg = text.split("## Что убивать")[1].split("## Замена клише")[0]
    table = {}
    for line in seg.splitlines():
        if not line.startswith("| ") or line.startswith("| Категория"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 3 or cols[0] in SKIP_CATS:
            continue
        rx = [phrase_to_regex(p) for p in re.findall(r"«([^»]+)»", cols[1])]
        table[cols[0]] = [re.compile(p) for p in rx if p]
    table["Навязчивое подлежащее"] = [
        re.compile(r"\bони\s+(?:говорят|считают|отмечают|утверждают)|\bэто\s+является\b")]
    return table


def count_bullets(t):
    """Маркированные пункты списка («— пункт») — разметка, а не ритмическое тире."""
    return len(re.findall(r"(?m)^\s*[—–]\s", t))


def measure(text, table):
    tn = norm(text)
    n = len(text)
    words = [len(s.split()) for s in re.split(r"(?<=[.!?…])\s+(?=[А-ЯЁA-Z«—\"(])", text)
             if len(s.split()) >= 3]
    det, total = {}, 0
    for cat, regexes in table.items():
        hits = [m.group(0) for r in regexes for m in r.finditer(tn)]
        if hits:
            det[cat] = hits
            total += len(hits)
    dashes = max(0, len(re.findall(r"\s—\s", text)) - count_bullets(text))
    median = st.median(words) if words else 0
    modal = round(100 * sum(1 for w in words if abs(w - median) <= 3) / len(words)) if words else 0
    return {
        "chars": n,
        "sentences": len(words),
        "markers": total,
        "markers_1000": round(1000 * total / n, 1) if n else 0,
        "by_category": det,
        "synonym_cliches": sum(len(re.findall(p, tn)) for p in SYNONYM_CLICHES.values()),
        "absolutes": len(re.findall(ABSOLUTES, tn)),
        "particles_1000": round(1000 * len(re.findall(
            r"\b(?:ну|вот|ведь|же|ли|хоть|уж|разве)\b|\b[а-яё]+-то\b", tn)) / n, 1) if n else 0,
        "dashes_1000": round(1000 * dashes / n, 1) if n else 0,
        "modal_share": modal,
        "short_share": round(100 * sum(1 for w in words if w <= 5) / len(words)) if words else 0,
        "long_share": round(100 * sum(1 for w in words if w >= 25) / len(words)) if words else 0,
        "len_sd": round(st.pstdev(words), 1) if words else 0,
        "uncertainty_words": len(re.findall(UNCERT, tn)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="файл .txt или каталог с .txt")
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--rhythm-threshold", type=int, default=50,
                    help="доля фраз в интервале ±3 от медианы, выше которой ритм считается ровным")
    args = ap.parse_args()
    table = load_markers()

    files = []
    if os.path.isdir(args.path):
        files = [os.path.join(args.path, f) for f in sorted(os.listdir(args.path)) if f.endswith(".txt")]
    else:
        files = [args.path]

    results = {os.path.splitext(os.path.basename(f))[0]: measure(open(f).read(), table) for f in files}
    print(f"{'текст':28}{'знаков':>7}{'марк':>6}{'/1000':>7}{'синон':>7}{'абс':>5}"
          f"{'част':>6}{'тире':>6}{'мод%':>6}{'кор%':>5}{'длн%':>5}{'sd':>6}  ритм")
    for name, r in results.items():
        flag = "ровный" if r["modal_share"] > args.rhythm_threshold and r["short_share"] == 0 else ""
        print(f"{name:28}{r['chars']:7}{r['markers']:6}{r['markers_1000']:7}{r['synonym_cliches']:7}"
              f"{r['absolutes']:5}{r['particles_1000']:6}{r['dashes_1000']:6}"
              f"{r['modal_share']:6}{r['short_share']:5}{r['long_share']:5}{r['len_sd']:6}  {flag}")
    if args.json_out:
        json.dump(results, open(args.json_out, "w"), ensure_ascii=False, indent=1)
        print("\nзаписано:", args.json_out)


if __name__ == "__main__":
    main()
