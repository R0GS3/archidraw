# -*- coding: utf-8 -*-
"""Трассировщик связей: ортогональный A* по сетке 10 px.

Правила, которые он держит:
  * линия не проходит через чужой элемент и через заголовок контейнера;
  * две разные связи не ложатся на одну линию (кроме связки «a, b => c»,
    которая намеренно сходится в общий ствол);
  * пересечение стоит дорого, излом стоит дорого, путь — дёшево;
  * подпись связи — тоже препятствие для остальных линий.
После первого прохода каждая связь снимается и прокладывается заново
с учётом остальных (rip-up and reroute).
"""
import heapq
import random

from .spec import text_w, wrap

G = 10
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))       # R D L U
SIDE = {"R": 0, "B": 1, "L": 2, "T": 3}
BEND, CROSS, OVER, TITLE = 38, 34, 420, 260
FL = 11                                          # кегль подписи


class Router:
    def __init__(self, sheet, width, height):
        self.s = sheet
        self.W, self.H = width // G + 4, height // G + 4
        n = self.W * self.H
        self.block = bytearray(n)       # 1 — внутри элемента
        self.base = [0] * n             # надбавка за близость к элементу
        self.edgeH = bytearray(n)       # по линии идёт горизонтальная рамка
        self.edgeV = bytearray(n)
        self.title = bytearray(n)
        self.cont = [None] * n          # самый глубокий контейнер клетки
        self.useH, self.useV, self.lab, self.tip = {}, {}, {}, {}
        self.boxes = list(sheet.root.boxes())
        self.leaves = [b for b in self.boxes if not b.children]
        self.conts = [b for b in self.boxes if b.children]
        self._paint()

    def c(self, x, y):
        return y * self.W + x

    def _paint(self):
        W = self.W
        tw = max(text_w(self.s.lead, 13), text_w(self.s.title, 21, True) + 60, text_w(self.s.nav, 12))
        for y in range(1, 11 if self.s.nav else 9 if self.s.lead else 6):
            for x in range(2, min(W, int((40 + tw) / G) + 2)):
                self.title[y * W + x] = 1    # заголовок листа
        for b in self.conts:             # предки идут раньше потомков
            x1, y1, x2, y2 = self.rect(b)
            for y in range(y1 + 1, y2):
                for x in range(x1 + 1, x2):
                    self.cont[y * W + x] = b
            for x in range(x1, x2 + 1):
                self.edgeH[y1 * W + x] = self.edgeH[y2 * W + x] = 1
            for y in range(y1, y2 + 1):
                self.edgeV[y * W + x1] = self.edgeV[y * W + x2] = 1
            for y in range(max(0, y1 - 1), y2 + 2):   # не жаться к рамке снаружи
                for x in range(max(0, x1 - 1), x2 + 2):
                    if y in (y1 - 1, y2 + 1) or x in (x1 - 1, x2 + 1):
                        self.base[y * W + x] += 2
            tw = max([text_w(s, 14, True) for s in b.lines] +
                     [text_w(s, 11) for s in b.dlines + b.rlines + b.tlines] + [0])
            tx = (b.x + 14 + tw) / G
            for y in range(y1, int((b.y + b.head - 6) // G) + 1):
                for x in range(x1, min(x2, int(tx) + 2)):
                    self.title[y * W + x] = 1
                for x in range(x2 - 2, x2 + 1):
                    self.title[y * W + x] = 1    # значок типа
        for b in self.leaves:
            x1, y1, x2, y2 = self.rect(b)
            for y in range(y1 - 1, y2 + 2):
                for x in range(x1 - 1, x2 + 2):
                    if 0 <= y < self.H and 0 <= x < W:
                        if x1 <= x <= x2 and y1 <= y <= y2:
                            self.block[y * W + x] = 1
                        else:
                            self.base[y * W + x] += 4

    @staticmethod
    def rect(b):
        return b.x // G, b.y // G, (b.x + b.w) // G, (b.y + b.h) // G

    # --- порты ------------------------------------------------------------
    def ports(self, e, box, other, key, own):
        """(клетка за границей, направление выхода, цена, порт)."""
        inward = other in _desc(box)
        x1, y1, x2, y2 = self.rect(box)
        want = e.attrs.get(key)
        res = []
        for name, d in SIDE.items():
            if want and name not in want:
                continue
            dx, dy = DIRS[d]
            if d in (0, 2):
                px = x2 if d == 0 else x1
                rng = [(px, y) for y in range(y1 + 1, y2)]
                mid = (y1 + y2) / 2
            else:
                py = y2 if d == 1 else y1
                rng = [(x, py) for x in range(x1 + 1, x2)]
                mid = (x1 + x2) / 2
            half = max(1.0, (len(rng)) / 2)
            for x, y in rng:
                off = abs((y if d in (0, 2) else x) - mid)
                cost = off * 1.1 + (6 if off > half - 1.5 else 0)
                p = self.c(x, y)
                if self.title[p] and (d == 3 or box.children):
                    cost += 60
                for k in (-1, 0, 1):
                    q = self.c(x + (k if d in (1, 3) else 0), y + (k if d in (0, 2) else 0))
                    us = self.port_use.get(q)
                    if us and us - own:
                        cost += OVER if k == 0 else 14
                sx, sy = (dx, dy) if not inward else (-dx, -dy)
                ox, oy = x + sx, y + sy
                if not (0 < ox < self.W - 1 and 0 < oy < self.H - 1):
                    continue
                dd = d if not inward else (d + 2) % 4
                if self.block[self.c(ox, oy)]:
                    continue
                res.append((self.c(ox, oy), dd, cost, (x, y)))
        return res

    # --- поиск ------------------------------------------------------------
    def find(self, e, own):
        W = self.W
        delta = (1, W, -1, -W)
        starts = self.ports(e, e.src, e.dst, "out", own)
        goals = {}
        for c, d, cost, p in self.ports(e, e.dst, e.src, "in", own):
            goals.setdefault(c, []).append(((d + 2) % 4, cost, p))
        if not starts or not goals:
            return None
        gx = [c % W for c in goals]
        gy = [c // W for c in goals]
        bx1, bx2, by1, by2 = min(gx), max(gx), min(gy), max(gy)
        family = set(e.src.chain()) | set(e.dst.chain()) | {e.src, e.dst, None}
        base, block, title = self.base, self.block, self.title
        edgeH, edgeV, cont = self.edgeH, self.edgeV, self.cont
        useH, useV, lab, tip = self.useH, self.useV, self.lab, self.tip
        dist, prev, heap = {}, {}, []
        for c, d, cost, p in starts:
            s = c * 4 + d
            if cost < dist.get(s, 1e9):
                dist[s] = cost
                prev[s] = (None, p)
                h = max(bx1 - c % W, 0, c % W - bx2) + max(by1 - c // W, 0, c // W - by2)
                heapq.heappush(heap, (cost + h, s))
        best, best_s, best_p = 1e9, None, None
        while heap:
            f, s = heapq.heappop(heap)
            if f >= best:
                break
            g = dist[s]
            c, d = s >> 2, s & 3
            x, y = c % W, c // W
            h = max(bx1 - x, 0, x - bx2) + max(by1 - y, 0, y - by2)
            if f > g + h + 1e-6:
                continue
            if c in goals:
                for gd, cost, p in goals[c]:
                    t = g + cost + (0 if gd == d else BEND + 16 if gd != (d + 2) % 4 else 1e6)
                    if t < best:
                        best, best_s, best_p = t, s, (p, gd)
            for nd in range(4):
                if nd == (d + 2) % 4:
                    continue
                n = c + delta[nd]
                nx, ny = n % W, n // W
                if nx < 1 or ny < 1 or nx >= W - 1 or ny >= self.H - 1 or block[n]:
                    continue
                w = 1 + base[n]
                if nd != d:
                    w += BEND
                    if prev[s][0] is None:
                        w += 16              # излом сразу у порта
                    o = (useH.get(c) or _E) | (useV.get(c) or _E)
                    if o and o - own:
                        w += 180
                hz = nd in (0, 2)
                same, cross = (useH, useV) if hz else (useV, useH)
                o = same.get(n)
                if o:
                    w = w + OVER if o - own else w - 0.5
                o = cross.get(n)
                if o and o - own:
                    w += CROSS
                for k in ((W, -W) if hz else (1, -1)):
                    o = same.get(n + k)
                    if o and o - own:
                        w += 5
                if hz and edgeH[n] or not hz and edgeV[n]:
                    w += 40
                if title[n]:
                    w += TITLE
                o = lab.get(n)
                if o and o - own:
                    w += 200
                o = tip.get(n)
                if o and o - own:
                    w += 60
                if cont[n] not in family:
                    w += 7              # чужой контейнер лучше обойти
                ng = g + w
                ns = n * 4 + nd
                if ng < dist.get(ns, 1e9):
                    dist[ns] = ng
                    prev[ns] = (s, None)
                    hh = max(bx1 - nx, 0, nx - bx2) + max(by1 - ny, 0, ny - by2)
                    heapq.heappush(heap, (ng + hh, ns))
        if best_s is None:
            return None
        cells, s = [best_p[0]], best_s
        while s is not None:
            c = s >> 2
            cells.append((c % W, c // W))
            s, p = prev[s]
        cells.append(p)
        cells.reverse()
        return cells

    # --- учёт занятости ---------------------------------------------------
    def occupy(self, e, on):
        """Записать/снять клетки пути и подписи."""
        i = e.idx

        def put(d, k):
            if on:
                d.setdefault(k, set()).add(i)
            elif k in d:
                d[k].discard(i)
                if not d[k]:
                    del d[k]
        p = e.cells
        for a, b in zip(p, p[1:]):
            d = self.useH if a[1] == b[1] else self.useV
            put(d, self.c(*a))
            put(d, self.c(*b))
        if p:
            put(self.port_use, self.c(*p[0]))
            put(self.port_use, self.c(*p[-1]))
            if len(p) > 7:                       # у наконечника не пересекаем
                for q in p[1:3] + p[-3:-1]:
                    put(self.tip, self.c(*q))
        if e.label_pos:
            x, y, w, h = e.label_pos
            for cy in range(int((y - 3) // G), int((y + h + 3) // G) + 1):
                for cx in range(int((x - 3) // G), int((x + w + 3) // G) + 1):
                    put(self.lab, self.c(cx, cy))

    # --- подписи ----------------------------------------------------------
    def place_label(self, e, own):
        e.label_pos, e.label_bad = None, 0
        if not e.label or not e.cells:
            return
        lw = int(e.attrs.get("lw", 130))
        e.label_lines = wrap(e.label, lw, FL)
        w = max(text_w(s, FL) for s in e.label_lines) + 6
        h = 13 * len(e.label_lines) + 2
        if len(e.label) == 1:
            w, h = 14, 16
        pts = compress(e.cells)
        total = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:])) * G
        cand, acc = [], 0
        at = float(e.attrs.get("at", 0.5))
        for a, b in zip(pts, pts[1:]):
            L = (abs(a[0] - b[0]) + abs(a[1] - b[1])) * G
            hz = a[1] == b[1]
            need = (w if hz else h) + 16
            steps = max(1, int(L // 10))
            for k in range(steps + 1):
                t = L * k / steps
                sx = (b[0] > a[0]) - (b[0] < a[0])
                sy = (b[1] > a[1]) - (b[1] < a[1])
                cx, cy = a[0] * G + sx * t, a[1] * G + sy * t
                m = min(t, L - t)
                pen = abs((acc + t) / total - at) * 60
                if m < need / 2:
                    pen += (need / 2 - m) * 2.2 + 20
                if not hz:
                    pen += 12
                cand.append((pen, cx, cy, (acc + t) / total))
            acc += L
        cand.sort()
        best = None
        for pen, cx, cy, rel in cand[:400]:
            if best and pen >= best[0]:
                break
            q = pen + self._hit(cx - w / 2, cy - h / 2, w, h, e, own)
            if best is None or q < best[0]:
                best = (q, cx, cy, rel, q - pen)
        _, cx, cy, rel, hit = best
        e.label_pos, e.label_rel, e.label_bad = (cx - w / 2, cy - h / 2, w, h), rel, hit

    def _hit(self, x, y, w, h, e, own):
        pen = 0
        for b in self.leaves:
            ox = min(x + w, b.x + b.w) - max(x, b.x)
            oy = min(y + h, b.y + b.h) - max(y, b.y)
            if ox > -2 and oy > -2:
                pen += 600 + max(ox, 0) * max(oy, 0) / 10
        for cy in range(int(y // G), int((y + h) // G) + 1):
            for cx in range(int(x // G), int((x + w) // G) + 1):
                px, py = cx * G, cy * G
                if not (x - 2 <= px <= x + w + 2 and y - 2 <= py <= y + h + 2):
                    continue
                c = self.c(cx, cy)
                for d in (self.useH, self.useV):
                    o = d.get(c)
                    if o and o - {e.idx} - (own if e.bundle else _E):
                        pen += 60
                if self.title[c]:
                    pen += 150
                if self.edgeH[c] or self.edgeV[c]:
                    pen += 9
                o = self.lab.get(c)
                if o and o - {e.idx}:
                    pen += 120
                if c in self.tip:
                    pen += 30
        return pen

    # --- главный цикл -----------------------------------------------------
    def run(self, passes=4, variant=0):
        self.port_use = {}
        es = [e for e in self.s.edges if not e.attrs.get("hide")]
        fam = {}
        for i, e in enumerate(es):
            e.idx, e.cells = i, []
            fam.setdefault(e.bundle or f"_{i}", set()).add(i)
        own = {e.idx: fam[e.bundle or f"_{e.idx}"] for e in es}

        def span(e):
            a, b = e.src, e.dst
            return abs(a.x + a.w / 2 - b.x - b.w / 2) + abs(a.y + a.h / 2 - b.y - b.h / 2)
        order = sorted(es, key=lambda e: (span(e), e.idx))
        if variant == 1:
            order.reverse()
        elif variant > 1:                   # чуть другой порядок прокладки
            rnd = random.Random(variant)
            order.sort(key=lambda e: span(e) * rnd.uniform(0.4, 1.6))
        for k in range(passes):
            changed = 0
            for e in order:
                old = list(e.cells)
                if old:
                    self.occupy(e, False)
                e.label_pos = None
                e.cells = self.find(e, own[e.idx]) or []
                self.place_label(e, own[e.idx])
                self.occupy(e, True)
                changed += e.cells != old
            if not changed:
                break
        for e in es:
            e.path = [(x * G, y * G) for x, y in compress(e.cells)] if e.cells else []
            e.own = own[e.idx]
        return es


_E = frozenset()


def best(sheet, w, h, judge, passes=4, variants=10):
    """Проложить связи в нескольких порядках и оставить самый чистый вариант.

    judge(sheet, router) -> (ошибки, предупреждения, пересечения).
    """
    top = None
    for v in range(variants):
        r = Router(sheet, w, h)
        es = r.run(passes, v)
        errs, warn, cross = judge(sheet, r)
        length = sum(len(e.cells) for e in es)
        bends = sum(max(0, len(e.path) - 2) for e in es)
        q = 1000 * len(errs) + 120 * len(warn) + 16 * cross + 6 * bends + length * 0.35
        if top is None or q < top[0]:
            snap = [(e, e.cells, e.path, e.label_pos, getattr(e, "label_rel", 0),
                     getattr(e, "label_lines", None)) for e in es]
            top = (q, snap, (errs, warn, cross))
    for e, cells, path, pos, rel, lines in top[1]:
        e.cells, e.path, e.label_pos, e.label_rel, e.label_lines = cells, path, pos, rel, lines
    return top[2]


def _desc(b):
    r = set()
    for c in b.children:
        r |= set(c.boxes())
    return r


def compress(cells):
    out = []
    for p in cells:
        if len(out) >= 2 and (out[-1][0] == out[-2][0] == p[0] or out[-1][1] == out[-2][1] == p[1]):
            out[-1] = p
        elif not out or out[-1] != p:
            out.append(p)
    return out
