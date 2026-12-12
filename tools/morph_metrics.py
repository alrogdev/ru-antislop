#!/usr/bin/env python3
"""Морфологические метрики: отглагольные существительные, цепочки родительного падежа,
причастия, зачины предложений. Зависимость: pymorphy3 + pymorphy3-dicts-ru.

    pip install pymorphy3 pymorphy3-dicts-ru
    python3 tools/morph_metrics.py corpus/my_texts

Читать числа только внутри одного регистра: разброс между жанрами больше, чем между
человеческим и машинным текстом того же жанра (см. references/benchmarks.md).
"""
import argparse, json, os, re
import pymorphy3

VERBAL_SUFFIX = ("ние", "тие", "ция", "ание", "ение", "ование", "ация", "изация")
TOKEN = re.compile(r"[А-ЯЁа-яё][А-ЯЁа-яё\-]*")
SEGMENT = re.compile(r"[,.!?;:—–()\[\]«»\"'…/\d]")
morph = pymorphy3.MorphAnalyzer()


def genitive_chains(text):
    """Цепочки родительного падежа внутри одного сегмента: запятая и тире их разрывают."""
    out = []
    for seg in SEGMENT.split(text):
        cur = []
        for w in TOKEN.findall(seg):
            p = morph.parse(w)[0]
            if p.tag.POS == "NOUN" and "gent" in p.tag.grammemes:
                cur.append(w)
            else:
                if len(cur) >= 2:
                    out.append(cur[:])
                cur = []
        if len(cur) >= 2:
            out.append(cur[:])
    return out


def analyse(text):
    tags = []
    for w in TOKEN.findall(text):
        p = morph.parse(w)[0]
        tags.append((p.tag.POS, set(p.tag.grammemes), p.normal_form))
    n = max(1, len(tags))
    nouns = [t for t in tags if t[0] == "NOUN"]
    verbs = [t for t in tags if t[0] == "VERB"]
    participles = [t for t in tags if t[0] in ("PRTF", "PRTS")]
    gerunds = [t for t in tags if t[0] == "GRND"]
    verbal = [t for t in nouns if t[2].endswith(VERBAL_SUFFIX)]
    chains = genitive_chains(text)

    sentences = [s for s in re.split(r"(?<=[.!?…])\s+", text) if len(s.split()) >= 3]
    verbal_starts = 0
    for s in sentences:
        w = TOKEN.search(s)
        if not w:
            continue
        p = morph.parse(w.group(0))[0]
        if p.tag.POS == "NOUN" and p.normal_form.endswith(VERBAL_SUFFIX):
            verbal_starts += 1

    return {
        "words": n,
        "nouns_1000": round(1000 * len(nouns) / n, 1),
        "verbs_1000": round(1000 * len(verbs) / n, 1),
        "participles_1000": round(1000 * len(participles) / n, 1),
        "gerunds_1000": round(1000 * len(gerunds) / n, 1),
        "verbal_nouns_share": round(100 * len(verbal) / max(1, len(nouns)), 1),
        "gen_chains_1000": round(1000 * sum(len(c) - 1 for c in chains) / n, 1),
        "gen_chain_max": max((len(c) for c in chains), default=0),
        "verbal_starts_share": round(100 * verbal_starts / max(1, len(sentences)), 1),
        "verb_noun": round(len(verbs) / max(1, len(nouns)), 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    files = ([os.path.join(args.path, f) for f in sorted(os.listdir(args.path)) if f.endswith(".txt")]
             if os.path.isdir(args.path) else [args.path])
    results = {os.path.splitext(os.path.basename(f))[0]: analyse(open(f).read()) for f in files}
    print(f"{'текст':28}{'слов':>7}{'сущ':>7}{'глаг':>7}{'прич':>7}{'деепр':>7}"
          f"{'отгл%':>7}{'родцеп':>8}{'макс':>6}{'снач%':>7}{'г/с':>5}")
    for name, r in results.items():
        print(f"{name:28}{r['words']:7}{r['nouns_1000']:7}{r['verbs_1000']:7}"
              f"{r['participles_1000']:7}{r['gerunds_1000']:7}{r['verbal_nouns_share']:7}"
              f"{r['gen_chains_1000']:8}{r['gen_chain_max']:6}{r['verbal_starts_share']:7}{r['verb_noun']:5}")
    if args.json_out:
        json.dump(results, open(args.json_out, "w"), ensure_ascii=False, indent=1)
        print("\nзаписано:", args.json_out)


if __name__ == "__main__":
    main()
