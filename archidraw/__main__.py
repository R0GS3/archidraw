# -*- coding: utf-8 -*-
"""archidraw — диаграммы ArchiMate 3.2 из текстовой нотации.

    python -m archidraw                 собрать все листы model/*.arch
    python -m archidraw 4.2 5.1         пересобрать только эти листы
    python -m archidraw --render        + PNG/PDF движком draw.io
    python -m archidraw --check         только проверки, без записи
    python -m archidraw --quality       таблица читаемости: кегль при печати, пересечения, объём
    python -m archidraw --src ПАПКА --out ПАПКА

Папка с листами ищется вверх от текущей: `model/` рядом с ней или выше.
Если её нет — берутся примеры из комплекта.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from . import catalog, check, codes, emit, layout, parse, route

HERE = os.path.dirname(os.path.abspath(__file__))          # пакет
PROJ = os.path.dirname(HERE)                               # корень проекта
NODE_JS = os.path.join(HERE, "render", "render.mjs")
SETUP = os.path.join(HERE, "render", "setup.sh")


def find_dirs(src=None, out=None):
    """Папка листов и папка результатов: флаги, иначе поиск вверх от текущей."""
    if src:
        src = os.path.abspath(src)
    else:
        d, src = os.getcwd(), None
        for _ in range(6):                  # не глубже шести уровней: дальше искать незачем
            if os.path.isdir(os.path.join(d, "model")):
                src = os.path.join(d, "model")
                break
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
        if src is None:
            src = os.path.join(PROJ, "examples")
    if out:
        out = os.path.abspath(out)
    elif os.path.basename(os.path.normpath(src)) == "model":
        out = os.path.join(os.path.dirname(src), "diagrams")
    else:                                   # примеры из комплекта: пишем в текущую
        out = os.path.join(os.getcwd(), "diagrams")
    return src, out


def build_one(args):
    path, reg, nav, near = args
    sh = parse.parse(path, reg)
    sh.nav = nav
    w, h = layout.run(sh)
    errs, warn, cross = route.best(sh, w, h, check.geometry, int(sh.opts.get("passes", 4)))
    warn = warn + check.attachments(sh)
    sem = check.semantics(sh)
    xml = emit.diagram_xml(sh, w, h, near)
    n_el = sum(1 for b in sh.root.boxes() if b.is_el)
    return dict(path=path, file=sh.file, num=sh.num, title=sh.title, lead=sh.lead, xml=xml, links=sh.links, size=sh.size, sem=sem,
                errs=errs, warn=warn, cross=cross, els=n_el, rels=len(sh.edges),
                cat=catalog.collect(sh))


MIN_PX = 11                # самый мелкий текст на листе: пояснение блока, пт при печати считается от него
A3, A4 = 420.0, 297.0      # ширина листа в мм: A3 альбомный и A4


def quality(res, width_mm=A3):
    """Что улучшить на листе: кегль при печати, пересечения, число элементов.

    Числа вместо «посмотри глазами»: агент или автор видит, где лист перегружен,
    не открывая картинку. Порог кегля — 6 пт: мельче не читается на бумаге.
    """
    rows = []
    for r in res:
        w, _ = r["size"]
        pt = MIN_PX * (width_mm / w) * 72 / 25.4
        notes = []
        if pt < 6:
            notes.append("мелко для печати: сократи ширину листа или разбей его")
        if r["cross"] > 3:
            notes.append(f"пересечений {r['cross']}: переставь соседей в row/col "
                         "или собери пучок линий в одну от группы")
        if r["els"] > 60:
            notes.append(f"элементов {r['els']}: лист-обзор и раскрытие лучше развести")
        rows.append((r, pt, notes))
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="archidraw", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sheets", nargs="*", help="номера листов (по умолчанию все)")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--scale", default="2")
    ap.add_argument("--src", help="папка с листами .arch (по умолчанию ищется model/ вверх от текущей)")
    ap.add_argument("--out", help="куда писать .drawio, PNG и PDF (по умолчанию diagrams/ рядом с model/)")
    ap.add_argument("--no-docs", action="store_true", help="не писать CATALOG.md и GALLERY.md")
    ap.add_argument("--album", default="Архитектура", help="имя общего PDF со всеми листами")
    ap.add_argument("--quality", action="store_true", help="таблица читаемости: кегль при печати, пересечения, объём")
    ap.add_argument("--strict", action="store_true", help="советы --quality считать замечаниями: для проверок в CI")
    a = ap.parse_args()
    src, out = find_dirs(a.src, a.out)
    docs = os.path.dirname(out)

    paths = sorted(glob.glob(os.path.join(src, "*.arch")))
    if not paths:
        sys.exit(f"в папке «{src}» нет файлов .arch")
    reg, errs = parse.scan_registry(paths)
    try:
        sheets = [parse.parse(p, reg) for p in paths]
        idx = codes.Index(sheets)
        errs += idx.errs
        for e in errs:
            print("  ✗", e)
        with ProcessPoolExecutor() as ex:
            res = list(ex.map(build_one, [
                (s.path, reg, idx.nav(s.num) if s.num in idx.titles else "",
                 [x.num for x in sheets if x.file == s.file]) for s in sheets]))
    except parse.ArchError as e:
        sys.exit(f"ошибка нотации: {e}")
    res.sort(key=lambda r: codes.key(r["num"]))
    bad = len(errs)
    for r in res:
        if a.sheets and r["num"] not in a.sheets:
            bad += len(r["sem"]) + len(r["errs"])
            continue
        w, h = r["size"]
        print(f"{r['num']:<6} {r['title'][:58]:58} {w:.0f}×{h:.0f} ({w / h:.2f})  "
              f"элементов {r['els']}, связей {r['rels']}, пересечений {r['cross']}")
        for e in r["sem"] + r["errs"]:
            print("     ✗", e)
        for e in r["warn"]:
            print("     !", e)
        bad += len(r["sem"]) + len(r["errs"])
    if a.quality:
        print()
        print(f"читаемость: кегль — самый мелкий текст листа при печати; ширина A3 {A3:.0f} мм, A4 {A4:.0f} мм")
        print(f"{'лист':<6}{'эл.':>5}{'связей':>8}{'пересеч.':>10}{'A3, пт':>9}{'A4, пт':>8}  что улучшить")
        for r, pt3, notes in quality([x for x in res if not a.sheets or x["num"] in a.sheets]):
            pt4 = pt3 * A4 / A3
            print(f"{r['num']:<6}{r['els']:>5}{r['rels']:>8}{r['cross']:>10}"
                  f"{pt3:>9.1f}{pt4:>8.1f}  {'; '.join(notes) or '—'}")
            if a.strict:
                bad += len(notes)
    if a.check:
        print("замечаний:", bad)
        return 1 if bad else 0

    os.makedirs(out, exist_ok=True)
    files = {}
    for r in res:
        files.setdefault(r["file"], []).append(r)
    todo = []
    for name, rs in files.items():
        p = os.path.join(out, name + ".drawio")
        emit.write(p, [r["xml"] for r in rs])
        if not a.sheets or any(r["num"] in a.sheets for r in rs):
            todo.append(p)
    if not a.no_docs:
        catalog.write(os.path.join(docs, "CATALOG.md"), res)
        codes.gallery(os.path.join(docs, "GALLERY.md"), res, idx, out)
    print(f"замечаний: {bad}; файлы: {out}")
    if a.render:
        node = shutil.which("node")
        if not node:
            sys.exit(f"для --render нужен Node.js 22 и один раз bash {SETUP}")
        env = dict(os.environ, AWS_LAMBDA_JS_RUNTIME="nodejs22.x", ONLY=json.dumps(a.sheets),
                   ALBUM_NAME=a.album,
                   STEMS=json.dumps({r["num"]: os.path.basename(r["path"])[:-5] for r in res}),
                   LINKS=json.dumps({r["num"]: [(i, idx.opened.get(c, c)) for i, c in r["links"]] for r in res}))
        subprocess.run([node, NODE_JS, os.path.join(out, "png"), a.scale] + todo, check=True, env=env)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
