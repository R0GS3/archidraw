# -*- coding: utf-8 -*-
"""Раскладка: вложенные строки/колонки/сетки, как flexbox.

Автор задаёт СТРУКТУРУ (что рядом, что под чем, что внутри чего),
код считает размеры по метрикам шрифта и выравнивает. Все координаты
кратны 10 — это сетка трассировщика.
"""
import math

from .spec import text_w, wrap

G = 10                    # шаг сетки
FS, FD = 13, 11           # кегль имени и описания
LH, LD = 16, 14           # высота строки
FT = 14                   # кегль заголовка контейнера
ICON = 26                 # место под значок типа справа
NAMEPAD = 52              # имя по центру: значок справа и столько же слева


EDGES = []                # подписанные связи листа: заполняет run()


def up(v, m=G):
    return int(math.ceil(v / m - 1e-9) * m)


def num(n, key, default):
    v = n.attrs.get(key)
    return int(v) if v not in (None, True) else default


def inherited(n, key, default):
    p = n
    while p is not None:
        if key in p.attrs and p is not n:
            return int(p.attrs[key])
        p = p.parent
    return default


def gaps(n):
    """Промежутки между соседями строки или колонки.

    Если соседей связывает подписанная линия, промежуток расширяется
    так, чтобы подпись не закрыла саму линию и наконечник.
    """
    gap = up(num(n, "gap", 30))
    ks, d = n.children, direction(n)
    res = [gap] * (len(ks) - 1)
    for i, (a, b) in enumerate(zip(ks, ks[1:])):
        for u, v, lab, lw in EDGES:
            if (a in u and b in v) or (a in v and b in u):
                ls = wrap(lab, lw, FD)
                need = max(text_w(s, FD) for s in ls) + 46 if d == "row" else 14 * len(ls) + 32
                res[i] = max(res[i], up(need))
    return res


def direction(n):
    if n.kind in ("row", "col", "grid"):
        return n.kind
    for k in ("row", "col", "grid"):
        if n.attrs.get(k):
            return k
    return "col"


def pads(n):
    """(слева, сверху, справа, снизу) внутри видимого контейнера."""
    if n.is_layout:
        return 0, 0, 0, 0
    p = up(num(n, "pad", 20))
    if n.attrs.get("side"):                      # заголовок в левой полосе
        return up(num(n, "side", 130)), p, p, p
    return p, n.head, p, p


def measure(n):
    """Снизу вверх: минимальные размеры."""
    n.tlines = ["см. " + ", ".join(n.to)] if n.to else []
    if n.kind == "space":
        n.mw, n.mh = num(n, "w", 0), num(n, "h", 0)
        return
    if not n.children:
        return _leaf(n)
    for c in n.children:
        measure(c)
    d, gap = direction(n), up(num(n, "gap", 30))
    ks = n.children
    if d == "row":
        iw = sum(c.mw for c in ks) + sum(gaps(n))
        ih = max(c.mh for c in ks)
    elif d == "col":
        iw = max(c.mw for c in ks)
        ih = sum(c.mh for c in ks) + sum(gaps(n))
    else:
        k = num(n, "cols", 2)
        vg = up(num(n, "vgap", gap))
        rows = [ks[i:i + k] for i in range(0, len(ks), k)]
        cw = max(c.mw for c in ks)
        iw = cw * k + gap * (k - 1)
        ih = sum(max(c.mh for c in r) for r in rows) + vg * (len(rows) - 1)
    if n.is_box and n.attrs.get("side"):
        wt = num(n, "side", 130) - 24
        n.lines, n.dlines = wrap(n.name, wt, FT, True), wrap(n.detail, wt, FD) if n.detail else []
        n.head = 18 * len(n.lines) + LD * (len(n.dlines) + len(n.tlines)) + 16
        ih = max(ih, n.head - 30)
    elif n.is_box:
        wt = max(iw, num(n, "w", 0) - 40, 120)
        n.lines = wrap(n.name, wt - ICON, FT, True)
        n.dlines = wrap(n.detail, wt - (0 if len(n.lines) else ICON), FD) if n.detail else []
        n.rlines = wrap(n.result, wt, FD) if n.result else []
        n.head = up(10 + 18 * len(n.lines) + LD * (len(n.dlines) + len(n.rlines) + len(n.tlines)) + 12)
    l, t, r, b = pads(n)
    n.mw = up(max(iw + l + r, num(n, "w", 0)), 20)
    n.mh = up(max(ih + t + b, num(n, "h", 0)))


def _rewrap(n):
    """Лист растянули — текст переносим заново по новой ширине."""
    if n.kind == "note":
        n.dlines = wrap(n.detail or n.name, n.w - 24, FD)
    elif n.is_box:
        a = wrap(n.name, n.w - NAMEPAD, FS, True)
        b = wrap(n.detail, n.w - 20, FD) if n.detail else []
        c = wrap(n.result, n.w - 20, FD, True) if n.result else []
        if len(a) <= len(n.lines) and len(b) <= len(n.dlines) and len(c) <= len(n.rlines):
            n.lines, n.dlines, n.rlines = a, b, c


def _leaf(n):
    w = num(n, "w", inherited(n, "cw", 180))
    if n.kind == "note":
        n.dlines = wrap(n.detail or n.name, w - 24, FD)
        n.mw, n.mh = up(w, 20), up(LD * len(n.dlines) + 18)
        return
    inner = w - 16
    # значок занимает правый верхний угол, имя стоит по центру
    n.lines = wrap(n.name, w - NAMEPAD, FS, True)
    n.dlines = wrap(n.detail, inner - 4, FD) if n.detail else []
    n.rlines = wrap(n.result, inner - 4, FD, True) if n.result else []
    need = max([text_w(s, FS, True) + NAMEPAD - 16 for s in n.lines] +
               [text_w(s, FD) + 4 for s in n.dlines] +
               [text_w(s, FD, True) + 4 for s in n.rlines]) + 16
    n.mw = up(max(w, need), 20)
    n.mh = up(max(num(n, "h", inherited(n, "ch", 50)),
                  LH * len(n.lines) + LD * (len(n.dlines) + len(n.rlines) + len(n.tlines)) + 18))


def _split(extra, k):
    """Разделить extra на k частей, кратных 20."""
    base = int(extra // k // 20 * 20)
    r = [base] * k
    rest = extra - base * k
    i = 0
    while rest >= 20:
        r[i] += 20
        rest -= 20
        i += 1
    return r


def arrange(n, x, y, w, h):
    """Сверху вниз: координаты."""
    n.x, n.y, n.w, n.h = x, y, w, h
    if not n.children:
        if w > n.mw:
            _rewrap(n)
        return
    l, t, r, b = pads(n)
    ix, iy, iw, ih = x + l, y + t, w - l - r, h - t - b
    d, gap, ks = direction(n), up(num(n, "gap", 30)), n.children
    gs = gaps(n)
    just = n.attrs.get("justify")
    if d == "row":
        ws = [c.mw for c in ks]
        extra = iw - sum(ws) - sum(gs)
        lead, add = 0, 0
        grow = [i for i, c in enumerate(ks) if c.attrs.get("grow")]
        if extra >= 20 and just == "between" and len(ks) > 1:
            add = extra // (len(ks) - 1) // 10 * 10
        elif extra >= 20 and just == "center":
            lead = extra // 2 // 10 * 10
        elif extra >= 20 and just != "start":
            idx = grow or [i for i, c in enumerate(ks) if c.children] or \
                [i for i, c in enumerate(ks) if c.kind != "space"]
            idx = [i for i in idx if not ks[i].attrs.get("fix")] or idx
            for i, e in zip(idx, _split(extra, len(idx))):
                ws[i] += e
            if ks[idx[-1]].children:            # остаток 10 px — крайнему
                ws[idx[-1]] += int(extra % 20 // 10 * 10)
        cx = ix + lead
        for c, cw, gp in zip(ks, ws, gs + [0]):
            ch, cy = _cross(n, c, ih, iy)
            arrange(c, cx, cy, cw, ch)
            cx += cw + gp + add
    elif d == "col":
        hs = [c.mh for c in ks]
        extra = ih - sum(hs) - sum(gs)
        lead, add = 0, 0
        grow = [i for i, c in enumerate(ks) if c.attrs.get("grow")]
        boxes = grow or [i for i, c in enumerate(ks) if c.children]
        if extra >= 10 and just == "center":
            lead = extra // 2 // 10 * 10
        elif extra >= 20 and boxes and just not in ("start", "between"):
            for i, e in zip(boxes, _split(extra, len(boxes))):
                hs[i] += e
        elif extra >= 10 and just != "start" and len(ks) > 1:
            add = extra // (len(ks) - 1) // 10 * 10
        elif extra >= 20 and just != "start":
            lead = extra // 2 // 10 * 10
        cy = iy + lead
        for c, ch, gp in zip(ks, hs, gs + [0]):
            cw, cx = iw, ix
            if c.attrs.get("fix") or c.attrs.get("self"):
                cw = c.mw
                a = c.attrs.get("self")
                cx = ix if a == "left" else ix + iw - cw if a == "right" \
                    else ix + (iw - cw) // 2 // 10 * 10
            arrange(c, cx, cy, cw, ch)
            cy += ch + gp + add
    else:
        k, vg = num(n, "cols", 2), up(num(n, "vgap", gap))
        rows = [ks[i:i + k] for i in range(0, len(ks), k)]
        cw = int((iw - gap * (k - 1)) / k // 20 * 20)
        # остаток ширины раздаём в промежутки
        hg = (iw - cw * k) // (k - 1) // 10 * 10 if k > 1 else 0
        rh = [max(c.mh for c in r0) for r0 in rows]
        ex = ih - sum(rh) - vg * (len(rows) - 1)
        if ex >= 10 * len(rows) and just != "start":
            if any(c.children for c in ks):
                rh = [a + ex // len(rows) // 10 * 10 for a in rh]
            elif len(rows) > 1:
                vg += ex // (len(rows) - 1) // 10 * 10
        cy = iy
        for r0, hh in zip(rows, rh):
            for i, c in enumerate(r0):
                arrange(c, ix + i * (cw + hg), cy, cw, hh)
            cy += hh + vg


def _cross(row, c, ih, iy):
    """Высота и y ребёнка в строке: контейнеры тянем, лист — умеренно."""
    a = c.attrs.get("self") or row.attrs.get("align")
    natural = c.mh
    leaf = not c.children
    if a is None:
        a = "center" if leaf and ih > natural * 1.7 + 20 else "stretch"
    if a == "stretch":
        return ih, iy
    if a == "top":
        return natural, iy
    if a == "bottom":
        return natural, iy + ih - natural
    return natural, iy + (ih - natural) // 2 // 10 * 10


def _up(n):
    """Узел и все его родители, включая невидимые строки и колонки."""
    r = set()
    while n is not None:
        r.add(n)
        n = n.parent
    return r


def run(sheet, x0=40, y0=110):
    y0 += 20 if sheet.nav else 0
    EDGES[:] = [(_up(e.src), _up(e.dst), e.label,
                 int(e.attrs.get("lw", 130)))
                for e in sheet.edges if e.label and len(e.label) > 1 and not e.attrs.get("hide")]
    measure(sheet.root)
    w = max(sheet.root.mw, num(sheet.root, "w", 0), int(sheet.opts.get("width", 0)) - 80)
    h = max(sheet.root.mh, int(sheet.opts.get("height", 0)))
    arrange(sheet.root, x0, y0, up(w, 20), up(h))
    return x0 + sheet.root.w, y0 + sheet.root.h
