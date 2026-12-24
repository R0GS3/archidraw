# -*- coding: utf-8 -*-
"""Проверки: смысл (таблица ArchiMate 3.2) и геометрия готового листа."""
from .spec import RELS, TYPES, allowed, allowed_letters

NEST = "cgir"            # композиция, агрегация, назначение, реализация


def attachments(sheet):
    """Предупреждения: ход, запуск или доступ, упирающийся в контейнер.

    Стрелка, заканчивающаяся на рамке, не показывает, куда именно входит
    поток. Для таких связей нужно указывать первый/последний шаг внутри
    контейнера (или явный вход, как nr_imp на листе 4.8). Структурные
    связи — реализация, обслуживание, композиция — в контейнер не
    входят: для них рамка и есть адресат.
    """
    warn = []
    # узлы размещения (t.node, t.sys, location) — адресаты сами: поток
    # между ноутбуком и Kaggle идёт от узла, а не от шага внутри него
    for e in sheet.edges:
        if e.sign not in ("->", "~>", "<..", "..>", "<..>") or e.attrs.get("hide"):
            continue
        for end, side in ((e.src, "выход"), (e.dst, "вход")):
            if end.children and end.kind in ("a.func", "a.comp", "a.proc", "t.func",
                                             "t.proc", "b.proc", "b.func", "group"):
                warn.append(f"стр.{e.line}: {RELS[e.sign][0]} {_nm(e.src)} {e.sign} {_nm(e.dst)}: "
                            f"{side} в контейнер {_nm(end)} — укажите шаг внутри")
    return warn


def _nm(n):
    return n.id or f"стр.{n.line}"


def semantics(sheet):
    errs = []
    for e in sheet.edges:
        if e.src.kind == "note" or e.dst.kind == "note":
            continue
        letter = RELS[e.sign][2]
        if not allowed(e.src.kind, e.dst.kind, letter):
            ok = allowed_letters(e.src.kind, e.dst.kind)
            errs.append(f"стр.{e.line}: {RELS[e.sign][0]} {TYPES[e.src.kind][0]} → {TYPES[e.dst.kind][0]} "
                        f"недопустима ({_nm(e.src)} {e.sign} {_nm(e.dst)}); можно: {ok}")
    for n in sheet.root.boxes():
        o = n.owner()
        if n.is_el and o is not None and o.is_el and not nest_rel(o, n):
            errs.append(f"стр.{n.line}: вложение {_nm(n)} ({TYPES[n.kind][0]}) в {_nm(o)} "
                        f"({TYPES[o.kind][0]}) не выражает допустимой структурной связи")
    return errs


def nest_rel(outer, inner):
    """Какую связь выражает вложенность: (буква, направление) или None."""
    want = inner.attrs.get("nest")
    for letter in (want,) if want else NEST:
        if allowed(outer.kind, inner.kind, letter):
            return letter, "out"
    for letter in (want,) if want else NEST:
        if letter in "ir" and allowed(inner.kind, outer.kind, letter):
            return letter, "in"
    # чтение/запись данных внутри компонента
    if allowed(outer.kind, inner.kind, "a"):
        return "a", "out"
    return None


def geometry(sheet, router):
    errs, warn = [], []
    es = [e for e in sheet.edges if not e.attrs.get("hide")]
    cross = 0
    for e in es:
        e._t = 0
        tag = f"{_nm(e.src)} {e.sign} {_nm(e.dst)}"
        if not e.path:
            errs.append(f"не проложена: {tag}")
            continue
        for b in router.leaves:
            if b in (e.src, e.dst):
                continue
            for (x1, y1), (x2, y2) in zip(e.path, e.path[1:]):
                if min(x1, x2) < b.x + b.w and max(x1, x2) > b.x and \
                        min(y1, y2) < b.y + b.h and max(y1, y2) > b.y:
                    errs.append(f"линия через элемент {_nm(b)}: {tag}")
                    break
        kin = {id(n) for x in (e.src, e.dst) for n in [x, *x.chain(), *x.boxes()]}
        for b in sheet.root.boxes():
            if b.kind in ("group", "note") or id(b) in kin or b in router.leaves:
                continue
            if any(b.x < x * 10 < b.x + b.w and b.y < y * 10 < b.y + b.h for x, y in e.cells):
                warn.append(f"линия через контейнер {_nm(b)}: {tag}")
        ov = 0
        for a, b in zip(e.cells, e.cells[1:]):
            d = router.useH if a[1] == b[1] else router.useV
            o1, o2 = d.get(router.c(*a), set()), d.get(router.c(*b), set())
            ov += bool((o1 & o2) - e.own)
            t = router.title[router.c(*b)]
            if t and b != e.cells[-1] and not getattr(e, "_t", 0):
                e._t = 1
                warn.append(f"линия по заголовку контейнера: {tag}")
        if ov:
            errs.append(f"наложение линий ({ov} кл.): {tag}")
        for c in e.cells[1:-1]:
            k = router.c(*c)
            h, v = router.useH.get(k, set()), router.useV.get(k, set())
            if (h | v) - e.own and h and v:
                cross += 1
        if e.label and e.label_bad >= 60:
            errs.append(f"подписи тесно ({e.label_bad:.0f}): {tag} «{e.label}»")
        if len(e.label or "") > 1 and e.label_pos and _tight(e):
            warn.append(f"подпись закрывает линию: {tag} «{e.label}»")
    return errs, warn, cross // 2


def _tight(e):
    """Подпись длиннее прямого участка, на котором стоит."""
    x, y, w, h = e.label_pos
    cx, cy = x + w / 2, y + h / 2
    room = 0
    for (x1, y1), (x2, y2) in zip(e.path, e.path[1:]):
        if y1 == y2 and abs(cy - y1) < 1 and min(x1, x2) - 1 <= cx <= max(x1, x2) + 1:
            room = max(room, abs(x1 - x2) - w)
        elif x1 == x2 and abs(cx - x1) < 1 and min(y1, y2) - 1 <= cy <= max(y1, y2) + 1:
            room = max(room, abs(y1 - y2) - h)
    return room < 18
