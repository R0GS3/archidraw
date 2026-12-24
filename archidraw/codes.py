# -*- coding: utf-8 -*-
"""Коды схем и сквозная трассировка.

Код — адрес блока. `4.1.3` на любом листе — один и тот же блок, а раскрыт он
ровно в одном месте: на листе с этим номером либо, для слоёв 1, 2, 3 и 5,
в разделе с этим кодом на листе слоя. На остальных листах блок закрыт.
"""
import glob
import os
import re


def level(code):
    return code.count(".") + 1


def parent(code):
    return code.rpartition(".")[0]


def key(code):
    return [int(x) if x.isdigit() else 99 for x in code.split(".")]


class Index:
    """Где каждый код раскрыт и где стоит чёрным ящиком."""

    def __init__(self, sheets):
        self.titles = {s.num: s.title for s in sheets}     # код → имя
        self.opened = {s.num: s.num for s in sheets}       # код → лист, где раскрыт
        self.used = {}                                     # код → листы, где стоит закрытым
        self.traced = {}                                   # код → листы с меткой «см. код»
        self.errs = []
        sections = {}
        for s in sheets:
            for n in s.root.boxes():
                c = n.code
                for t in n.to:
                    self.traced.setdefault(t, set()).add(s.num)
                if not c:
                    continue
                if not n.children:
                    self.used.setdefault(c, set()).add(s.num)
                elif c == s.num:
                    if n.title != s.title:
                        self.err(s, n, f"имя блока «{n.title}» не совпадает с именем листа «{s.title}»")
                elif parent(c) == s.num and level(c) == 2 and c not in self.titles:
                    sections[c] = (s, n)
                else:
                    self.err(s, n, f"блок {c} раскрыт не на своём листе — здесь он должен быть закрыт")
        for c, (s, n) in sections.items():
            self.titles[c], self.opened[c] = n.title, s.num
        self.sections = set(sections)
        for s in sheets:
            self._sheet(s)

    def err(self, s, n, text):
        self.errs.append(f"лист {s.num}, стр.{n.line if n else 1}: {text}")

    def _sheet(self, s):
        want = f"{s.num} {s.title}"
        have = os.path.basename(s.path)[:-5]
        if have != want:
            self.err(s, None, f"файл называется «{have}», а должен «{want}»")
        if level(s.num) > 1:
            if s.num not in {n.code for n in s.root.boxes() if n.children}:
                self.err(s, None, f"на листе нет рамки самого блока {s.num}")
            if parent(s.num) not in self.used.get(s.num, ()):
                self.err(s, None, f"блока {s.num} нет на схеме уровнем выше ({parent(s.num)})")
        for n in s.root.boxes():
            for c in ([n.code] if n.code else []) + n.to:
                if c not in self.opened:
                    self.err(s, n, f"код {c} есть, а схемы с таким кодом нет")
            for c in re.findall(r"(?:лист|схем|раздел)\w* (\d(?:\.\d+)*)", n.detail):
                if c not in self.opened:
                    self.err(s, n, f"в тексте ссылка на {c}, такой схемы нет")

    def children(self, code):
        return sorted((c for c in self.opened if parent(c) == code), key=key)

    def nav(self, num):
        """Строка под заголовком: откуда пришли и куда идти дальше."""
        out = []
        if level(num) > 1:
            out.append(f"Выше: {parent(num)} {self.titles[parent(num)]}")
        kids = [c for c in self.children(num) if c not in self.sections]
        if kids:
            out.append("Подробнее: " + ", ".join(kids))
        used = sorted(self.used.get(num, set()) - {parent(num)}, key=key)
        if used:
            out.append("Стоит чёрным ящиком на: " + ", ".join(used))
        back = sorted((c for c in self.traced.get(num, set())), key=key)
        if back:
            out.append("Ссылаются: " + ", ".join(back))
        return "  |  ".join(out)


def is_trace(sheet, e):
    """Связь уходит с листа: на другом конце чужой блок или шаг чужой схемы."""
    if level(sheet.num) < 2:
        return False
    for n in (e.src, e.dst):
        if n.children or n.code.startswith(sheet.num + "."):
            continue
        if n.code or n.home and level(n.home) > 1 and e.sign in ("->", "~>"):
            return True
    return False


def gallery(path, res, idx, diagrams=None):
    """GALLERY.md: дерево кодов и все листы картинками."""
    from urllib.parse import quote
    pdfs = sorted(glob.glob(os.path.join(diagrams, "*.pdf"))) if diagrams else []
    out = ["# Все схемы", "", "Файл собран генератором `archidraw`. Руками не править.", ""]
    if pdfs:                              # общий PDF со всеми листами, если он есть
        name = os.path.basename(pdfs[0])
        rel = os.path.relpath(pdfs[0], os.path.dirname(os.path.abspath(path))).replace(os.sep, "/")
        out += [f"Одним файлом, коды в нём кликаются: [{name}]({quote(rel)}).", ""]
    out += ["| Код | Схема | Стоит чёрным ящиком на | Ссылаются меткой «см.» |", "|---|---|---|---|"]
    link = lambda c: f"[{c}](#{anchor(c)})"
    anchor = lambda c: "s" + idx.opened[c].replace(".", "-")
    for c in sorted(idx.opened, key=key):
        pad = "&nbsp;" * 6 * (level(c) - 1)
        sec = f" — раздел на листе {idx.opened[c]}" if c in idx.sections else ""
        us = ", ".join(link(x) for x in sorted(idx.used.get(c, ()), key=key))
        tr = ", ".join(link(x) for x in sorted(idx.traced.get(c, ()), key=key))
        out.append(f"| {link(c)} | {pad}{idx.titles[c]}{sec} | {us} | {tr} |")
    base = os.path.dirname(os.path.abspath(path))
    for r in res:
        png = os.path.relpath(os.path.join(diagrams or "diagrams", "png", f"{r['num']} {r['title']}.png"),
                              base).replace(os.sep, "/")
        png = quote(png)
        out += ["", f'<a id="{anchor(r["num"])}"></a>', "", f"## {r['num']} {r['title']}", "", r["lead"], "",
                f"[![{r['num']} {r['title']}]({png})]({png})"]
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
