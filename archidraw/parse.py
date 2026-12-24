# -*- coding: utf-8 -*-
"""Разбор текстовой нотации .arch → дерево раскладки + список связей.

Полное описание нотации — в NOTATION.md рядом с проектом.
"""
import re

from .spec import REL_SIGNS, STATES, TYPES

LAYOUT = {"row", "col", "grid", "space"}
INHERIT = ("st", "code")         # что ref берёт у определения


class ArchError(Exception):
    pass


class Node:
    def __init__(self, kind, line):
        self.kind = kind          # код типа, row/col/grid/space, note, legend
        self.line = line
        self.id = None
        self.name = ""
        self.detail = ""
        self.result = ""          # что вышло на сквозном примере листа
        self.code = ""            # адрес блока: 4.1.3 (см. codes.py)
        self.title = ""           # имя без кода
        self.to = []              # метки трассировки «см. код»
        self.home = ""            # у ref — лист, где элемент определён
        self.attrs = {}
        self.children = []
        self.parent = None        # родитель в дереве раскладки
        self.x = self.y = self.w = self.h = 0
        self.lines = []           # строки имени
        self.dlines = []          # строки описания
        self.rlines = []          # строки результата
        self.tlines = []          # строка трассировки
        self.head = 0             # высота шапки контейнера

    @property
    def is_layout(self):
        return self.kind in LAYOUT

    @property
    def is_el(self):
        return self.kind in TYPES

    @property
    def is_box(self):
        return not self.is_layout

    def boxes(self):
        """Все видимые узлы поддерева (сам узел — первым)."""
        if self.is_box:
            yield self
        for c in self.children:
            yield from c.boxes()

    def owner(self):
        """Ближайший видимый контейнер."""
        p = self.parent
        while p is not None and p.is_layout:
            p = p.parent
        return p

    def chain(self):
        r, p = [], self.owner()
        while p is not None:
            r.append(p)
            p = p.owner()
        return r


class Edge:
    def __init__(self, src, dst, sign, label, attrs, bundle, line):
        self.src, self.dst, self.sign = src, dst, sign
        self.label, self.attrs, self.bundle, self.line = label, attrs, bundle, line
        self.path = []
        self.label_pos = None
        self.label_lines = []


class Sheet:
    def __init__(self, path):
        self.path = path
        self.file = self.num = self.title = self.lead = self.nav = ""
        self.opts = {}
        self.flows = {}           # код → (имя, цвет)
        self.root = None
        self.edges = []
        self.by_id = {}
        self.warnings = []


_ATTR = re.compile(r"\s*\{([^{}]*)\}\s*$")


def _attrs(s):
    m = _ATTR.search(s)
    if not m:
        return s.rstrip(), {}
    d = {}
    for tok in m.group(1).split():
        k, _, v = tok.partition("=")
        d[k] = v if v else True
    return s[:m.start()].rstrip(), d


_NODE = re.compile(r'^(\S+)(?:\s+([\w.\-]+))?(?:\s+"([^"]*)")?(?:\s*(?:\|\s*|(?=>>))(.*))?$')
_SIGN = re.compile(r"\s(" + "|".join(re.escape(s) for s in REL_SIGNS) + r")\s")


def parse(path, registry=None):
    """registry: id → (kind, name, detail) — общий реестр модели (для ref)."""
    registry = registry if registry is not None else {}
    sh = Sheet(path)
    root = Node("col", 0)
    root.attrs["gap"] = "40"
    stack = [(-1, root)]
    mode = "head"
    for i, raw in enumerate(open(path, encoding="utf-8-sig"), 1):
        line = raw.rstrip()
        body = line.strip()
        if not body or body.startswith("#"):
            continue
        if body.startswith("@"):
            key, _, val = body[1:].partition(" ")
            val = val.strip()
            if key == "flow":
                m = re.match(r'(\S+)\s+"([^"]+)"\s+(#\w{6})', val)
                if not m:
                    raise ArchError(f"{path}:{i}: @flow КОД \"имя\" #цвет")
                sh.flows[m.group(1)] = (m.group(2), m.group(3))
            elif key == "sheet":
                sh.num, _, sh.title = val.partition(" ")
            elif key == "links":
                mode = "links"
            elif key == "layout":
                mode = "layout"
            elif key == "opt":
                sh.opts.update(_attrs("{" + val + "}")[1])
            elif key in ("file", "lead"):
                setattr(sh, key, val)
            else:
                raise ArchError(f"{path}:{i}: неизвестная директива @{key}")
            continue
        if mode == "links":
            _edge(sh, body, i)
            continue
        indent = len(line) - len(line.lstrip())
        text, at = _attrs(body)
        m = _NODE.match(text)
        if not m:
            raise ArchError(f"{path}:{i}: не разобрал «{body}»")
        kind, nid, name, detail = m.groups()
        n = Node(kind, i)
        n.attrs, n.id = at, nid
        n.name = name or ""
        n.detail, n.result = split_result(detail)
        if kind == "ref":
            if nid not in registry:
                raise ArchError(f"{path}:{i}: ref {nid}: элемент нигде не определён")
            k, nm, dt, inherit = registry[nid]
            if name and "code" in inherit:
                raise ArchError(f"{path}:{i}: у блока с кодом одно имя на всех листах: уберите «{name}»")
            n.kind, n.name = k, name or nm
            if detail is None or not n.detail:       # «ref id >> результат» — пояснение прежнее
                n.detail = split_result(dt)[0]
                n.result = n.result or split_result(dt)[1]
            n.attrs.setdefault("ref", True)
            for a, v in inherit.items():
                if a != "home":
                    n.attrs.setdefault(a, v)
            n.home = inherit["home"]
            if "code" not in inherit and k != "group":   # чужой элемент сам говорит, где описан
                n.attrs.setdefault("to", n.home)
        elif kind not in TYPES and kind not in LAYOUT and kind != "note":
            raise ArchError(f"{path}:{i}: неизвестный тип «{kind}»")
        if n.attrs.get("st") and n.attrs["st"] not in STATES:
            raise ArchError(f"{path}:{i}: неизвестное состояние «{n.attrs['st']}»")
        n.code, n.title = n.attrs.get("code", ""), n.name
        n.to = [c for c in str(n.attrs.get("to", "")).split(",") if c and c != sh.num]
        if n.code:
            n.name = f"{n.code} {n.name}"
        if n.is_el and not n.id:
            raise ArchError(f"{path}:{i}: у элемента нет id")
        while stack[-1][0] >= indent:
            stack.pop()
        n.parent = stack[-1][1]
        n.parent.children.append(n)
        stack.append((indent, n))
        if n.id:
            if n.id in sh.by_id:
                raise ArchError(f"{path}:{i}: id «{n.id}» повторён")
            sh.by_id[n.id] = n
    sh.root = root
    _chains(sh, root)
    for e in sh.edges:
        for end in (e.src, e.dst):
            if end not in sh.by_id:
                raise ArchError(f"{path}:{e.line}: нет элемента «{end}»")
        e.src, e.dst = sh.by_id[e.src], sh.by_id[e.dst]
        if e.attrs.get("f") and e.attrs["f"] not in sh.flows:
            raise ArchError(f"{path}:{e.line}: поток {e.attrs['f']} не объявлен")
    return sh


def split_result(detail):
    """«пояснение >> результат» → (пояснение, результат)."""
    d, _, r = (detail or "").partition(">>")
    return d.strip(), r.strip()


def _chains(sh, n):
    """Свойство chain: соседи внутри контейнера связаны по порядку.

    Знак выбирает тип соседей: действие → действие — запуск,
    действие → данные — запись, данные → действие — чтение.
    """
    f = n.attrs.get("chain")
    if f:
        ks = [c for c in n.children if c.is_el]
        for a, b in zip(ks, ks[1:]):
            if not a.id or not b.id:
                raise ArchError(f"{sh.path}:{n.line}: chain — у звеньев нужны id")
            at = {} if f is True else {"f": f}
            if passive(b.kind) and not passive(a.kind):
                sh.edges.append(Edge(a.id, b.id, "..>", "", at, None, b.line))
            elif passive(a.kind) and not passive(b.kind):
                sh.edges.append(Edge(b.id, a.id, "<..", "", at, None, b.line))
            else:
                sh.edges.append(Edge(a.id, b.id, "->", "", at, None, b.line))
    for c in n.children:
        _chains(sh, c)


def passive(kind):
    return kind in TYPES and TYPES[kind][3] == "passive" or kind == "artifact"


def _edge(sh, body, i):
    text, at = _attrs(body)
    m = _SIGN.search(" " + text + " ")
    if not m:
        raise ArchError(f"{sh.path}:{i}: нет знака связи в «{body}»")
    t = " " + text + " "
    left, sign, right = t[:m.start()], m.group(1), t[m.end():]
    dst, _, label = right.partition(" : ")
    srcs = [s.strip() for s in left.split(",")]
    dsts = [s.strip() for s in dst.split(",")]
    many = len(srcs) * len(dsts) > 1
    for s in srcs:
        for d in dsts:
            b = f"b{i}" if many and not at.get("split") else None
            # у общего ствола подпись одна, у последней линии: её рисуют поверх остальных
            last = s == srcs[-1] and d == dsts[-1]
            sh.edges.append(Edge(s, d, sign, label.strip() if last or not b else "", at, b, i))


def scan_registry(paths):
    """Первый проход: собрать определения элементов со всех листов."""
    reg, where, errs = {}, {}, []
    for p in paths:
        mode, num, home = "head", "", ""
        for i, raw in enumerate(open(p, encoding="utf-8-sig"), 1):
            b = raw.strip()
            if b.startswith("@"):
                mode = b[1:].split()[0]
                num = b.split()[1] if mode == "sheet" else num
                continue
            if mode != "layout" or not b or b.startswith("#"):
                continue
            text, at = _attrs(b)
            if raw[0] != " ":                # раздел листа слоя точнее, чем лист
                home = at.get("code", num)
            m = _NODE.match(text)
            if m and m.group(1) in TYPES and m.group(2) and m.group(1) != "group":
                k, nid, name, dt = m.groups()
                if nid in reg:
                    errs.append(f"{p}:{i}: {nid} уже определён в {where[nid]} — используйте ref")
                reg[nid] = (k, name or "", (dt or "").strip(), {"home": home, **{a: at[a] for a in INHERIT if a in at}})
                where[nid] = f"{p}:{i}"
    return reg, errs
