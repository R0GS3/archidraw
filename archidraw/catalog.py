# -*- coding: utf-8 -*-
"""Каталог модели: таблицы элементов и связей по листам — сырьё для отчёта."""
from .check import nest_rel
from .spec import LETTER, RELS, TYPES


def collect(sh):
    els, rels = [], []
    for n in sh.root.boxes():
        if not n.is_el:
            continue
        els.append((n.id, n.kind, n.name.replace("\\n", " "), "; на примере: ".join(t for t in (n.detail, n.result) if t).replace("\\n", " ")))
        o = n.owner()
        if o is not None and o.is_el and o.kind != "group" and n.kind != "group":
            r = nest_rel(o, n)
            if r:
                a, b = (o, n) if r[1] == "out" else (n, o)
                rels.append((a.name, LETTER[r[0]][1].split(" (")[0], b.name, "вложенность"))
    for e in sh.edges:
        rels.append((e.src.name, RELS[e.sign][1], e.dst.name, e.label.replace("\\n", " ")))
    return els, rels


def write(path, res):
    out = ["# Каталог модели", "",
           "Файл собран генератором `archidraw` из `model/*.arch`. Руками не править.", ""]
    uniq = {}
    for r in res:
        for i, k, n, d in r["cat"][0]:
            if k != "group":
                uniq.setdefault(i, (k, n))
    nr = sum(len(r["cat"][1]) for r in res)
    out += [f"Листов: {len(res)}. Уникальных элементов: {len(uniq)}. Связей на листах: {nr}.", ""]
    esc = lambda s: s.replace("|", "\\|").replace("\n", " ")
    for r in res:
        els, rels = r["cat"]
        out += [f"## {r['num']} {r['title']}", "", "| Элемент | Тип ArchiMate 3.2 | Пояснение |", "|---|---|---|"]
        out += [f"| {esc(n)} | {TYPES[k][1]} ({TYPES[k][0]}) | {esc(d)} |" for i, k, n, d in els]
        out += ["", "| Источник | Связь | Цель | Подпись |", "|---|---|---|---|"]
        out += [f"| {esc(a)} | {t} | {esc(b)} | {esc(l)} |" for a, t, b, l in rels]
        out.append("")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out))
