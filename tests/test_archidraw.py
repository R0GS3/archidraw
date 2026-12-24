# -*- coding: utf-8 -*-
"""Проверки без внешних зависимостей: python -m unittest discover -s tests

Тесты держат два обещания генератора: примеры из examples/ собираются без
замечаний, а таблица допустимых связей соответствует ArchiMate 3.2 (Appendix B).
"""
import glob
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from archidraw import check, emit, layout, parse, route, spec  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")
TEMPLATES = os.path.join(ROOT, "templates")


def sheet(path, reg):
    sh = parse.parse(path, reg)
    w, h = layout.run(sh)
    route.best(sh, w, h, check.geometry, 2)
    return sh, w, h


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = sorted(glob.glob(os.path.join(EXAMPLES, "*.arch")))
        cls.reg, cls.reg_errs = parse.scan_registry(cls.paths)

    def test_examples_exist(self):
        self.assertGreaterEqual(len(self.paths), 2)

    def test_registry_clean(self):
        """Элементы не определены дважды, у каждого ref есть определение."""
        self.assertEqual(self.reg_errs, [])

    def test_sheets_clean(self):
        """Раскладка и семантика: ни одной ошибки на примерах."""
        for p in self.paths:
            with self.subTest(sheet=os.path.basename(p)):
                sh, _, _ = sheet(p, self.reg)
                self.assertEqual(check.semantics(sh), [])

    def test_drawio_is_valid(self):
        """emit пишет открываемый файл draw.io с родными фигурами ArchiMate 3."""
        for p in self.paths:
            with self.subTest(sheet=os.path.basename(p)):
                sh, w, h = sheet(p, self.reg)
                xml = emit.diagram_xml(sh, w, h, [sh.num])
                self.assertTrue('shape=mxgraph.archimate3' in xml, "нет родных фигур ArchiMate")
                out = os.path.join(tempfile.mkdtemp(), "проба.drawio")
                emit.write(out, [xml])
                with open(out, encoding="utf-8") as f:
                    self.assertTrue(f.read(64).startswith("<mxfile"), "файл не открыть в draw.io")

    def test_cli_check(self):
        """Команда --check возвращает 0 и не пишет файлов."""
        out = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, "-m", "archidraw", "--check",
                            "--src", EXAMPLES, "--out", out],
                           cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH=ROOT))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.listdir(out), [])


class Templates(unittest.TestCase):
    """Шаблоны — рабочий мини-пример с кодами и ref: агент копирует структуру, а не изобретает."""

    def test_templates_clean(self):
        paths = sorted(glob.glob(os.path.join(TEMPLATES, "*.arch")))
        self.assertEqual(len(paths), 2, "шаблон = обзор + раскрытие")
        reg, errs = parse.scan_registry(paths)
        self.assertEqual(errs, [])
        sheets = [parse.parse(p, reg) for p in paths]
        from archidraw import codes
        idx = codes.Index(sheets)                 # коды, рамки, файл = «КОД Название»
        self.assertEqual(idx.errs, [])
        for p in paths:
            with self.subTest(sheet=os.path.basename(p)):
                sh, _, _ = sheet(p, reg)
                self.assertEqual(check.semantics(sh), [])


class Quality(unittest.TestCase):
    """--quality: числа читаемости, а не «посмотри глазами»."""

    def test_thresholds(self):
        from archidraw.__main__ import quality
        ok = dict(size=(1500, 400), cross=0, els=6, num="1", rels=5)
        tight = dict(size=(2600, 900), cross=8, els=120, num="2", rels=20)
        rows = quality([ok, tight])
        self.assertEqual(rows[0][2], [], "простой лист не должен получать советов")
        self.assertEqual(len(rows[1][2]), 3, "мелко + пересечения + перегруз")
        self.assertAlmostEqual(rows[0][1], 8.7, places=1)     # кегль 11 px на 1500 px = A3

    def test_examples_readable(self):
        from archidraw.__main__ import quality
        for p in sorted(glob.glob(os.path.join(EXAMPLES, "*.arch"))):
            with self.subTest(sheet=os.path.basename(p)):
                sh, w, h = sheet(p, None)
                els = sum(1 for b in sh.root.boxes() if b.is_el)
                r = dict(size=(w, h), cross=0, els=els, num=sh.num, rels=len(sh.edges))
                self.assertEqual(quality([r])[0][2], [])


class Matrix(unittest.TestCase):
    """Таблица допустимости связей — по Appendix B спецификации 3.2."""

    def test_allowed(self):
        self.assertTrue(spec.allowed("b.func", "b.obj", "a"))     # функция пишет объект
        self.assertTrue(spec.allowed("b.proc", "b.func", "c"))    # функция внутри процесса
        self.assertTrue(spec.allowed("b.event", "b.proc", "t"))   # событие запускает процесс
        self.assertFalse(spec.allowed("b.obj", "b.func", "c"))    # данные не состоят из поведения

    def test_every_relation_has_letter(self):
        for sign, (name, ru, letter, style) in spec.RELS.items():
            self.assertIn(letter, spec.LETTER, sign)
            self.assertTrue(style, sign)


if __name__ == "__main__":
    unittest.main()
