# -*- coding: utf-8 -*-
"""Собирает архив проекта для передачи: python3 make_zip.py [куда.zip]

Кладёт рядом папку целиком, кроме мусора сборки, и кладёт внутрь общий префикс
archidraw-<версия>/, чтобы распаковка не рассыпала файлы по текущей папке.
Имя файла внутри архива пишется в UTF-8 — русские названия листов не ломаются
(у `git archive` и старых архиваторов с этим беда).
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {"__pycache__", "diagrams", "dist", "build", ".git", ".pytest_cache"}
SKIP_END = (".egg-info", ".pyc", ".pyo")


def version():
    src = os.path.join(HERE, "archidraw", "__init__.py")
    for line in open(src, encoding="utf-8"):
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip("\"'")
    return "0.0.0"


def main():
    v = version()
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), f"archidraw-{v}.zip")
    prefix = f"archidraw-{v}"
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(HERE):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for f in sorted(files):
                if f.endswith(SKIP_END):
                    continue
                p = os.path.join(root, f)
                z.write(p, os.path.join(prefix, os.path.relpath(p, HERE)))
                n += 1
    print(f"{out}: файлов {n}, размер {os.path.getsize(out) // 1024} КБ")


if __name__ == "__main__":
    main()
