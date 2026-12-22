# -*- coding: utf-8 -*-
"""La pantalla en blanco al abrir el sistema (4–7 s en un teléfono de gama media) la causaban los guiones del <head> sin defer: ECharts (1 MB) y MapLibre (0,8 MB) se descargaban
y ejecutaban ANTES de pintar nada. Ahora todo guion externo va diferido y los guiones del cuerpo esperan a que los diferidos estén cargados."""
import glob
import os
import re
import unittest

DOCS = os.path.join(os.path.dirname(__file__), "..", "docs")
PAGINAS = sorted(glob.glob(os.path.join(DOCS, "*.html")))


class GuionesDiferidos(unittest.TestCase):
    def test_hay_paginas(self):
        self.assertGreater(len(PAGINAS), 15)

    def test_todo_guion_externo_va_diferido(self):
        for p in PAGINAS:
            t = open(p, encoding="utf-8").read()
            for tag in re.findall(r"<script\b[^>]*\bsrc=[^>]*>", t):
                self.assertRegex(tag, r"\b(defer|async)\b|type=.module", os.path.basename(p) + ": " + tag[:90])

    def test_los_guiones_del_cuerpo_esperan_a_los_diferidos(self):
        for p in PAGINAS:
            t = open(p, encoding="utf-8").read()
            cuerpo = t.split("</head>", 1)[1] if "</head>" in t else ""
            for m in re.finditer(r"<script>(.*?)</script>", cuerpo, re.S):
                js = m.group(1).lstrip()
                if "HECHOS_SIN_" in js:
                    continue
                self.assertTrue(js.startswith('document.addEventListener("DOMContentLoaded"'), os.path.basename(p) + ": " + js[:70])

    def test_marca_es_idempotente(self):
        import marca
        for p in PAGINAS:
            t = open(p, encoding="utf-8").read()
            self.assertEqual(marca.esperar_guiones(marca.diferir(t)), t, os.path.basename(p))


if __name__ == "__main__":
    unittest.main()
